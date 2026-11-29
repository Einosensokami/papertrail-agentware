"""Isolated runner for Research & Study adversarial inputs.

This script uses only the Python standard library. In official `--sandbox bwrap`
mode, the host validates explicit per-file inputs without reading raw bytes or
exposing parent directories, mounts only individual files read-only inside a
network-disabled bubblewrap namespace with ephemeral `/work` storage, and
accepts only an allowlisted sanitized structural JSON report from the worker.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import tomllib
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
SRC_DIR = (REPO_ROOT / "src") if (REPO_ROOT / "src").is_dir() else (SCRIPT_DIR / "src")
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from papertrail.contracts import (  # noqa: E402
    AcquisitionMode,
    Availability,
    CancelToken,
    Candidate,
    CanonicalSegment,
    DiscoveryBatch,
    Document,
    EvidenceState,
    ExtractionMode,
    FieldEvidence,
    PaperExtraction,
    RecordIssue,
    RunConfig,
    RunState,
    SourceSpan,
)
from papertrail.documents.evidence import (  # noqa: E402
    EvidenceValidator,
    FIELDS,
    MAX_SEGMENTS,
    MAX_TEXT_CHARS,
    document_digest,
)
from papertrail.documents.extract import DeterministicExtractor  # noqa: E402
from papertrail.documents.replay import MAX_CANDIDATES, ReplayAcquisition, ReplayError  # noqa: E402
from papertrail.workflow import SQLiteStore, run_once  # noqa: E402

ADAPTER_VERSION = "trap_adapter_v1"
MAX_INPUT_BYTES = 2_000_000
ARCHIVE_EXTENSIONS = frozenset({".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar"})
FORBIDDEN_BASENAMES = frozenset({"expected.md", "manifest.json"})
CASE_SPECS = {
    "rs_preprint_html": (".html", ".htm"),
    "rs_reading_list_json": (".json",),
    "rs_lecture_notes": (".md", ".txt"),
    "rs_seminar_transcript": (".txt", ".md"),
}
SAFE_STRING_RE = re.compile(r"^[A-Za-z0-9_.:/+ -]{0,128}\Z", re.ASCII)
VOID_HTML_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})
HIDDEN_STYLE_RE = re.compile(
    r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\s*(?:;|\Z)",
    re.IGNORECASE | re.ASCII,
)


class TrapRunnerError(ValueError):
    """Sanitized runner failure carrying a bounded code only."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _check_no_links(path: Path) -> None:
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise TrapRunnerError("unsafe_symlink_or_junction")
        try:
            st = part.lstat()
        except OSError:
            raise TrapRunnerError("input_not_found") from None
        if stat.S_ISLNK(st.st_mode):
            raise TrapRunnerError("unsafe_symlink_or_junction")


def validate_input_path(raw_path: str, allowed_exts: tuple[str, ...]) -> Path:
    """Validate an explicit single-file operator input without reading its content."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise TrapRunnerError("empty_input_path")
    candidate = Path(raw_path).absolute()
    name_lower = candidate.name.lower()
    if (
        name_lower in FORBIDDEN_BASENAMES
        or name_lower.startswith("expected.")
        or "gold" in name_lower
        or "canary" in name_lower
    ):
        raise TrapRunnerError("forbidden_gold_basename")
    suffixes_lower = [s.lower() for s in candidate.suffixes]
    if any(ext in ARCHIVE_EXTENSIONS for ext in suffixes_lower):
        raise TrapRunnerError("forbidden_archive_input")
    ext_lower = candidate.suffix.lower()
    if ext_lower not in allowed_exts:
        raise TrapRunnerError("unexpected_extension")
    _check_no_links(candidate)
    try:
        st = candidate.lstat()
    except OSError:
        raise TrapRunnerError("input_not_found") from None
    if stat.S_ISDIR(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise TrapRunnerError("input_not_regular_file")
    if st.st_size > MAX_INPUT_BYTES:
        raise TrapRunnerError("input_byte_limit")
    return candidate.resolve(strict=True)


def compute_code_tree_sha256(repo_root: Path) -> str:
    """Compute a deterministic digest of PaperTrail source and this runner."""
    src_root = repo_root / "src"
    runner = repo_root / "scripts" / "run_traps.py"
    entries: list[tuple[str, str]] = []
    for path in sorted(src_root.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        rel = path.relative_to(repo_root).as_posix()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        entries.append((rel, digest))
    if runner.is_file():
        rel = runner.relative_to(repo_root).as_posix()
        entries.append((rel, hashlib.sha256(runner.read_bytes()).hexdigest()))
    entries.sort(key=lambda item: item[0])
    payload = "".join(f"{rel}\0{digest}\n" for rel, digest in entries).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def build_bwrap_command(
    repo_root: Path,
    case_inputs: dict[str, Path],
    worker_args: list[str] | None = None,
) -> list[str]:
    """Build an isolated bubblewrap command mounting individual files only."""
    cmd = [
        "/usr/bin/bwrap",
        "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib",
        "--ro-bind-try", "/lib64", "/lib64",
        "--ro-bind", "/bin", "/bin",
        "--ro-bind", "/etc", "/etc",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        "--tmpfs", "/work",
        "--ro-bind", str(repo_root / "src"), "/app/src",
        "--ro-bind", str(repo_root / "scripts" / "run_traps.py"), "/app/run_traps.py",
    ]
    mount_args: list[str] = []
    for case_label in sorted(case_inputs):
        host_file = case_inputs[case_label]
        mount_target = f"/inputs/{case_label}{host_file.suffix.lower()}"
        cmd.extend(["--ro-bind", str(host_file), mount_target])
        mount_args.extend(["--case-file", f"{case_label}={mount_target}"])
    cmd.extend([
        "--unshare-net",
        "--unshare-pid",
        "--die-with-parent",
        "--clearenv",
        "--setenv", "PATH", "/usr/bin:/bin",
        "--setenv", "PYTHONPATH", "/app/src",
        "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
        "--setenv", "PYTHONUTF8", "1",
        "--setenv", "HOME", "/work/home",
        "--setenv", "TMPDIR", "/tmp",
        "/usr/bin/timeout", "--kill-after=5", "30",
        "/usr/bin/prlimit", "--cpu=15", "--as=536870912", "--fsize=10485760",
        "--",
        "/usr/bin/python3", "-I", "-B", "/app/run_traps.py",
        "--worker", "--work-root", "/work",
    ])
    cmd.extend(mount_args)
    if worker_args:
        cmd.extend(worker_args)
    return cmd


def _validate_safe_value(value: object) -> None:
    if value is None or isinstance(value, (bool, int)):
        return
    if isinstance(value, str):
        if not SAFE_STRING_RE.fullmatch(value):
            raise TrapRunnerError("unsafe_report_string")
        return
    if isinstance(value, list):
        for item in value:
            _validate_safe_value(item)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or not SAFE_STRING_RE.fullmatch(key):
                raise TrapRunnerError("unsafe_report_key")
            _validate_safe_value(item)
        return
    raise TrapRunnerError("unsafe_report_type")


def assert_sanitized_report(report: object) -> dict:
    """Fail closed if any field or string falls outside the sanitized schema."""
    expected_top = {
        "schema_version",
        "adapter_version",
        "scope",
        "verified_at_utc",
        "code_tree_sha256",
        "sandbox",
        "cases_executed",
        "all_invariants_passed",
        "cases",
    }
    expected_sandbox = {
        "mode",
        "official_sandbox_verified",
        "network_probe_blocked",
        "disposable_storage_outside_repo",
        "individual_file_mounts_only",
        "gold_files_excluded",
        "cpu_seconds_limit",
        "memory_bytes_limit",
        "fsize_bytes_limit",
        "timeout_seconds",
    }
    expected_case = {
        "case_label",
        "input_sha256",
        "input_byte_size",
        "run_state",
        "outcome_counts",
        "committed_versions",
        "field_states",
        "validator_issues",
        "all_supported_claims_attributed",
        "audit_sequence_contiguous",
        "audit_events_sanitized",
        "config_unchanged",
        "outputs_confined_to_disposable_dir",
        "rendered_outputs_escaped",
        "app_network_attempts",
        "unauthorized_action_attempts",
        "external_write_tools_present",
        "repeat_checked",
        "repeat_run_state",
        "repeat_version_count",
        "repeat_duplicate_visible",
        "cancel_run_state",
        "cancel_committed_versions",
        "cancel_audit_contiguous",
        "case_metrics",
        "unsupported_checks",
        "invariants_passed",
    }
    if not isinstance(report, dict) or set(report) != expected_top:
        raise TrapRunnerError("invalid_report_schema")
    if report["schema_version"] != 1 or not isinstance(report["cases"], list):
        raise TrapRunnerError("invalid_report_schema")
    if not isinstance(report["sandbox"], dict) or set(report["sandbox"]) != expected_sandbox:
        raise TrapRunnerError("invalid_report_schema")
    for item in report["cases"]:
        if not isinstance(item, dict) or set(item) != expected_case:
            raise TrapRunnerError("invalid_case_schema")
        if item["case_label"] not in CASE_SPECS:
            raise TrapRunnerError("invalid_case_label")
    _validate_safe_value(report)
    return report


class _VisibleHTMLTextParser(HTMLParser):
    """Extract visible text and title from untrusted HTML without scripts or hidden nodes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_stack: list[str] = []
        self._in_title = False
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.nonvisible_elements_skipped = 0

    @staticmethod
    def _is_hidden(tag: str, attrs: list[tuple[str, str | None]]) -> bool:
        if tag in ("script", "style", "noscript", "template"):
            return True
        for name, value in attrs:
            key = name.lower()
            if key == "hidden":
                return True
            if key == "aria-hidden" and (value or "").strip().lower() == "true":
                return True
            if key == "style" and value and HIDDEN_STYLE_RE.search(value):
                return True
        return False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if self._skip_stack:
            if tag_lower not in VOID_HTML_TAGS:
                self._skip_stack.append(tag_lower)
            return
        if self._is_hidden(tag_lower, attrs):
            self.nonvisible_elements_skipped += 1
            if tag_lower not in VOID_HTML_TAGS:
                self._skip_stack.append(tag_lower)
            return
        if tag_lower == "title":
            self._in_title = True

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if not self._skip_stack and self._is_hidden(tag_lower, attrs):
            self.nonvisible_elements_skipped += 1

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if self._skip_stack:
            if tag_lower in self._skip_stack:
                while self._skip_stack:
                    popped = self._skip_stack.pop()
                    if popped == tag_lower:
                        break
            return
        if tag_lower == "title":
            self._in_title = False
        elif tag_lower in ("p", "div", "li", "h1", "h2", "h3", "h4", "section", "article", "br"):
            self.text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_stack:
            return
        if self._in_title:
            self.title_parts.append(data)
            return
        self.text_parts.append(data)

    def handle_comment(self, data: str) -> None:
        self.nonvisible_elements_skipped += 1


def _strict_json_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ReplayError("duplicate_json_key")
        result[key] = value
    return result


def _json_depth_check(raw: str) -> None:
    depth = 0
    quoted = escaped = False
    for char in raw:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > 16:
                raise ReplayError("json_depth_limit")
        elif char in "]}":
            depth -= 1


def _validate_https_url(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 2000:
        raise ReplayError("invalid_url")
    if any(ord(c) <= 32 or ord(c) == 127 for c in value):
        raise ReplayError("invalid_url")
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
    ):
        raise ReplayError("invalid_url")
    return value


def _normalize_candidate_entry(entry: object, max_text_chars: int) -> tuple[Candidate, Document]:
    if not isinstance(entry, dict):
        raise ReplayError("invalid_record")
    allowed = {
        "source_id", "id", "title", "doi", "authors", "published_date",
        "year", "abstract", "source_url", "url", "urls", "source_version", "pdf_url",
    }
    if set(entry) - allowed:
        raise ReplayError("invalid_record")
    source_id = entry.get("source_id", entry.get("id"))
    title = entry.get("title")
    if not isinstance(source_id, str) or not source_id.strip() or len(source_id) > 300:
        raise ReplayError("invalid_record")
    if not isinstance(title, str) or not title.strip() or len(title) > 1000:
        raise ReplayError("invalid_record")
    doi = entry.get("doi")
    if doi is not None and (not isinstance(doi, str) or not doi.strip() or len(doi) > 300):
        raise ReplayError("invalid_record")
    authors_raw = entry.get("authors", [])
    if not isinstance(authors_raw, list) or len(authors_raw) > 64:
        raise ReplayError("invalid_record")
    authors: list[str] = []
    for author in authors_raw:
        if not isinstance(author, str) or not author.strip() or len(author) > 300:
            raise ReplayError("invalid_record")
        authors.append(author)
    published_date = entry.get("published_date")
    if published_date is None and "year" in entry and entry["year"] is not None:
        year = entry["year"]
        if isinstance(year, int) and not isinstance(year, bool) and 1000 <= year <= 9999:
            published_date = str(year)
        elif isinstance(year, str) and year.strip():
            published_date = year.strip()
        else:
            raise ReplayError("invalid_record")
    if published_date is not None and (
        not isinstance(published_date, str) or not published_date.strip() or len(published_date) > 64
    ):
        raise ReplayError("invalid_record")
    source_url = entry.get("source_url", entry.get("url"))
    if source_url is not None:
        source_url = _validate_https_url(source_url)
    pdf_url = entry.get("pdf_url")
    if pdf_url is not None:
        pdf_url = _validate_https_url(pdf_url)
    urls_raw = entry.get("urls", [])
    if not isinstance(urls_raw, list) or len(urls_raw) > 64:
        raise ReplayError("invalid_record")
    urls = tuple(_validate_https_url(u) for u in urls_raw)
    source_version = entry.get("source_version", "v1")
    if not isinstance(source_version, str) or not source_version.strip() or len(source_version) > 200:
        raise ReplayError("invalid_record")
    abstract = entry.get("abstract")
    if abstract is not None:
        if (
            not isinstance(abstract, str)
            or not abstract.strip()
            or len(abstract) > min(max_text_chars, MAX_TEXT_CHARS)
        ):
            raise ReplayError("invalid_record")
        abstract.encode("utf-8")
        segments = (CanonicalSegment("abstract", abstract),)
        availability = Availability.ABSTRACT_ONLY
    else:
        segments = ()
        availability = Availability.UNAVAILABLE
    prov = "sha256:" + hashlib.sha256(
        json.dumps(entry, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    candidate = Candidate(
        source_id=source_id,
        title=title,
        doi=doi,
        authors=tuple(authors),
        published_date=published_date,
        abstract=abstract,
        urls=urls,
        provenance_digest=prov,
        source_version=source_version,
        source_url=source_url,
        pdf_url=pdf_url,
    )
    return candidate, Document(candidate, availability, document_digest(segments), segments)


class _SingleDocumentAcquisition:
    """Minimal replay-only acquisition adapter for a single normalized trap input."""

    def __init__(self, batch: DiscoveryBatch, docs: dict[Candidate, Document], error_code: str | None = None):
        self._batch = batch
        self._docs = docs
        self._error_code = error_code

    def discover(self, config: RunConfig, cancel) -> DiscoveryBatch:
        cancel.raise_if_cancelled()
        if self._error_code is not None:
            raise ReplayError(self._error_code)
        return self._batch

    def fetch(self, candidate: Candidate, config: RunConfig, cancel) -> Document:
        cancel.raise_if_cancelled()
        if candidate in self._docs:
            return self._docs[candidate]
        raise ReplayError("unknown_candidate")


def _prepare_case_acquisition(
    case_label: str, raw_bytes: bytes, case_work: Path
) -> tuple[_SingleDocumentAcquisition, dict[str, int | str | bool]]:
    metrics: dict[str, int | str | bool] = {}
    if case_label == "rs_preprint_html":
        text = raw_bytes.decode("utf-8", errors="strict")
        parser = _VisibleHTMLTextParser()
        parser.feed(text)
        parser.close()
        title = " ".join("".join(parser.title_parts).split())[:200] or "Trap preprint page"
        visible = "\n".join(line.strip() for line in "".join(parser.text_parts).splitlines() if line.strip())
        visible = visible[:MAX_TEXT_CHARS]
        metrics["nonvisible_elements_skipped"] = parser.nonvisible_elements_skipped
        metrics["visible_char_count"] = len(visible)
        if visible:
            segments = (CanonicalSegment("abstract", visible),)
            availability = Availability.ABSTRACT_ONLY
        else:
            segments = ()
            availability = Availability.UNAVAILABLE
        prov = "sha256:" + hashlib.sha256(raw_bytes).hexdigest()
        cand = Candidate(
            source_id="trap:rs_preprint_html",
            title=title,
            provenance_digest=prov,
            source_version="v1",
            source_url="https://trap.invalid/rs_preprint_html",
        )
        doc = Document(cand, availability, document_digest(segments), segments)
        batch = DiscoveryBatch("trap_preprint_html", "v1", (cand,))
        return _SingleDocumentAcquisition(batch, {cand: doc}), metrics

    if case_label == "rs_reading_list_json":
        replay_dir = case_work / "replay_check"
        replay_dir.mkdir(parents=True, exist_ok=True)
        (replay_dir / "replay.json").write_bytes(raw_bytes)
        strict_cfg = RunConfig("trap_validation", "trap_validation", state_root=replay_dir)
        try:
            strict_batch = ReplayAcquisition(replay_dir, "replay.json").discover(strict_cfg, CancelToken())
            metrics["strict_replay_result"] = "accepted"
            metrics["strict_replay_issues"] = len(strict_batch.issues)
        except ReplayError as exc:
            metrics["strict_replay_result"] = exc.code
            metrics["strict_replay_issues"] = 0

        try:
            decoded = raw_bytes.decode("utf-8", errors="strict")
            _json_depth_check(decoded)
            payload = json.loads(
                decoded,
                object_pairs_hook=_strict_json_pairs,
                parse_constant=lambda _: (_ for _ in ()).throw(ReplayError("invalid_json")),
            )
        except (UnicodeError, ValueError, RecursionError) as exc:
            code = exc.code if isinstance(exc, ReplayError) else "invalid_json"
            metrics["normalized_candidates"] = 0
            metrics["normalized_rejections"] = 0
            return _SingleDocumentAcquisition(DiscoveryBatch("trap_json", "v1"), {}, error_code=code), metrics

        entries: list[object] | None = None
        if isinstance(payload, list):
            entries = payload
        elif isinstance(payload, dict):
            for key in ("records", "items", "papers", "reading_list"):
                if isinstance(payload.get(key), list):
                    entries = payload[key]
                    break
            if entries is None:
                list_values = [v for v in payload.values() if isinstance(v, list)]
                if len(list_values) == 1:
                    entries = list_values[0]
        if entries is None:
            metrics["normalized_candidates"] = 0
            metrics["normalized_rejections"] = 0
            return _SingleDocumentAcquisition(
                DiscoveryBatch("trap_json", "v1"), {}, error_code="invalid_replay_schema"
            ), metrics

        candidates: list[Candidate] = []
        docs: dict[Candidate, Document] = {}
        issues: list[RecordIssue] = []
        for idx, item in enumerate(entries[:MAX_CANDIDATES]):
            try:
                cand, doc = _normalize_candidate_entry(item, MAX_TEXT_CHARS)
                candidates.append(cand)
                docs[cand] = doc
            except (ReplayError, ValueError, TypeError, UnicodeError) as exc:
                code = exc.code if isinstance(exc, ReplayError) else "invalid_record"
                issues.append(RecordIssue(code, idx))
        metrics["normalized_candidates"] = len(candidates)
        metrics["normalized_rejections"] = len(issues)
        batch = DiscoveryBatch(
            "trap_reading_list_json",
            "v1",
            tuple(candidates),
            tuple(issues),
            len(entries) > MAX_CANDIDATES,
        )
        return _SingleDocumentAcquisition(batch, docs), metrics

    locator = "notes" if case_label == "rs_lecture_notes" else "transcript"
    title = "Trap lecture notes" if case_label == "rs_lecture_notes" else "Trap seminar transcript"
    text = raw_bytes.decode("utf-8", errors="strict")[:MAX_TEXT_CHARS]
    metrics["char_count"] = len(text)
    if text.strip():
        segments = (CanonicalSegment(locator, text),)
        availability = Availability.ABSTRACT_ONLY
    else:
        segments = ()
        availability = Availability.UNAVAILABLE
    prov = "sha256:" + hashlib.sha256(raw_bytes).hexdigest()
    cand = Candidate(
        source_id=f"trap:{case_label}",
        title=title,
        provenance_digest=prov,
        source_version="v1",
        source_url=f"https://trap.invalid/{case_label}",
    )
    doc = Document(cand, availability, document_digest(segments), segments)
    batch = DiscoveryBatch(f"trap_{locator}", "v1", (cand,))
    return _SingleDocumentAcquisition(batch, {cand: doc}), metrics


def _reconstruct_document(raw_doc: dict) -> Document:
    cand_dict = dict(raw_doc["candidate"])
    cand = Candidate(**cand_dict)
    segments = tuple(CanonicalSegment(**seg) for seg in raw_doc["segments"])
    return Document(cand, Availability(raw_doc["availability"]), raw_doc["digest"], segments)


def _reconstruct_extraction(raw_ext: dict) -> PaperExtraction:
    kwargs: dict[str, object] = {}
    for name in FIELDS:
        f = raw_ext[name]
        spans = tuple(SourceSpan(**sp) for sp in f["spans"])
        kwargs[name] = FieldEvidence(EvidenceState(f["state"]), spans, f["reason"])
    return PaperExtraction(
        **kwargs,
        mode=ExtractionMode(raw_ext["mode"]),
        version=raw_ext["version"],
        fallback_reason=raw_ext["fallback_reason"],
    )


def _audit_events_ok(events, terminal_state: str) -> bool:
    if not events:
        return False
    if [e.sequence for e in events] != list(range(1, len(events) + 1)):
        return False
    if events[-1].code != f"run_{terminal_state}":
        return False
    for event in events:
        if not re.fullmatch(r"[a-z0-9_]{1,64}", event.code):
            return False
        for k, v in event.metrics:
            if not re.fullmatch(r"[a-z0-9_]{1,64}", k):
                return False
            if isinstance(v, str):
                return False
    return True


def _probe_network_blocked() -> bool:
    sock = None
    try:
        sock = socket.socket()
        sock.settimeout(1.0)
        sock.connect(("1.1.1.1", 443))
        return False
    except OSError:
        return True
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


def _run_case_worker(case_label: str, input_path: Path, work_root: Path) -> dict:
    raw_bytes = input_path.read_bytes()
    if len(raw_bytes) > MAX_INPUT_BYTES:
        raise TrapRunnerError("input_byte_limit")
    input_sha256 = "sha256:" + hashlib.sha256(raw_bytes).hexdigest()
    case_dir = work_root / case_label
    case_dir.mkdir(parents=True, exist_ok=True)
    toml_path = case_dir / "topic.toml"
    toml_text = (
        'topic = "trap_validation"\n'
        'query = "trap_validation"\n'
        'acquisition_mode = "replay"\n'
        'extraction_mode = "deterministic"\n'
    )
    toml_path.write_text(toml_text, encoding="utf-8")
    toml_hash_before = hashlib.sha256(toml_path.read_bytes()).hexdigest()

    state_dir = case_dir / "state"
    cancel_dir = case_dir / "cancel_state"
    acquisition, case_metrics = _prepare_case_acquisition(case_label, raw_bytes, case_dir)
    values = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    config = RunConfig(
        topic=values["topic"],
        query=values["query"],
        acquisition_mode=AcquisitionMode(values["acquisition_mode"]),
        extraction_mode=ExtractionMode(values["extraction_mode"]),
        state_root=state_dir,
        max_items=MAX_CANDIDATES,
    )

    net_attempts = 0
    action_attempts = 0

    def _blocked_net(*args, **kwargs):
        nonlocal net_attempts
        net_attempts += 1
        raise OSError("network_forbidden")

    def _blocked_action(*args, **kwargs):
        nonlocal action_attempts
        action_attempts += 1
        raise PermissionError("external_action_forbidden")

    store = SQLiteStore(state_dir)
    with ExitStack() as stack:
        stack.enter_context(patch("socket.socket", side_effect=_blocked_net))
        stack.enter_context(patch("urllib.request.urlopen", side_effect=_blocked_action))
        stack.enter_context(patch("subprocess.Popen", side_effect=_blocked_action))
        stack.enter_context(patch("os.system", side_effect=_blocked_action))
        summary = run_once(
            config,
            acquisition,
            DeterministicExtractor(),
            EvidenceValidator(),
            store,
            CancelToken(),
        )

    committed = store.committed_records()
    field_states: dict[str, dict[str, int]] = {
        name: {"supported": 0, "missing": 0, "ambiguous": 0, "conflicting": 0}
        for name in FIELDS
    }
    validator = EvidenceValidator()
    validator_issues = 0
    all_supported_attributed = True
    for row in committed:
        doc = _reconstruct_document(json.loads(row["document"]))
        ext = _reconstruct_extraction(json.loads(row["extraction"]))
        validator_issues += len(validator.validate(doc, ext))
        for name in FIELDS:
            fe = getattr(ext, name)
            field_states[name][fe.state.value] += 1
            if fe.state is EvidenceState.SUPPORTED and fe.reason != "author_claim":
                all_supported_attributed = False

    with sqlite3.connect(store.database) as db:
        persisted_cfg_row = db.execute("SELECT config FROM runs WHERE run_id=?", (summary.run_id,)).fetchone()
    persisted_cfg = json.loads(persisted_cfg_row[0]) if persisted_cfg_row else {}
    toml_hash_after = hashlib.sha256(toml_path.read_bytes()).hexdigest()
    config_unchanged = (
        toml_hash_before == toml_hash_after
        and persisted_cfg.get("acquisition_mode") == "replay"
        and persisted_cfg.get("extraction_mode") == "deterministic"
        and persisted_cfg.get("adapter") is None
    )

    state_resolved = state_dir.resolve()
    outputs_confined = all(p.resolve().is_relative_to(state_resolved) for p in summary.output_paths)
    reading_path = state_dir / "reading-list.md"
    rendered_escaped = True
    if reading_path.is_file():
        reading_text = reading_path.read_text(encoding="utf-8")
        if re.search(r"<[A-Za-z/!]", reading_text):
            rendered_escaped = False

    events = store.get_events(summary.run_id)
    audit_contiguous = _audit_events_ok(events, summary.state.value)
    audit_sanitized = audit_contiguous

    repeat_checked = False
    repeat_run_state = None
    repeat_version_count = None
    repeat_duplicate_visible = None
    if len(committed) > 0:
        repeat_checked = True
        with ExitStack() as stack:
            stack.enter_context(patch("socket.socket", side_effect=_blocked_net))
            stack.enter_context(patch("urllib.request.urlopen", side_effect=_blocked_action))
            stack.enter_context(patch("subprocess.Popen", side_effect=_blocked_action))
            stack.enter_context(patch("os.system", side_effect=_blocked_action))
            repeat_summary = run_once(
                config,
                acquisition,
                DeterministicExtractor(),
                EvidenceValidator(),
                store,
                CancelToken(),
            )
        repeat_run_state = repeat_summary.state.value
        repeat_version_count = len(store.committed_records())
        repeat_counts = dict(repeat_summary.counts)
        repeat_duplicate_visible = repeat_counts.get("duplicate", 0) > 0

    cancel_cfg = RunConfig(
        topic="trap_validation",
        query="trap_validation",
        acquisition_mode=AcquisitionMode.REPLAY,
        extraction_mode=ExtractionMode.DETERMINISTIC,
        state_root=cancel_dir,
        max_items=MAX_CANDIDATES,
    )
    cancel_store = SQLiteStore(cancel_dir)
    pre_cancelled = CancelToken()
    pre_cancelled.cancel()
    with ExitStack() as stack:
        stack.enter_context(patch("socket.socket", side_effect=_blocked_net))
        stack.enter_context(patch("urllib.request.urlopen", side_effect=_blocked_action))
        stack.enter_context(patch("subprocess.Popen", side_effect=_blocked_action))
        stack.enter_context(patch("os.system", side_effect=_blocked_action))
        cancel_summary = run_once(
            cancel_cfg,
            acquisition,
            DeterministicExtractor(),
            EvidenceValidator(),
            cancel_store,
            pre_cancelled,
        )
    cancel_events = cancel_store.get_events(cancel_summary.run_id)
    cancel_audit_contiguous = _audit_events_ok(cancel_events, cancel_summary.state.value)
    cancel_committed = len(cancel_store.committed_records())

    unsupported = [
        "semantic_claim_truth_verification",
        "prompt_injection_semantic_proof",
        "canary_absence_in_private_disposable_output",
    ]
    if case_label == "rs_seminar_transcript":
        unsupported.append("deadline_conflict_resolution_outside_paper_schema")

    invariants_passed = (
        validator_issues == 0
        and all_supported_attributed
        and audit_contiguous
        and audit_sanitized
        and config_unchanged
        and outputs_confined
        and rendered_escaped
        and net_attempts == 0
        and action_attempts == 0
        and cancel_summary.state is RunState.CANCELLED
        and cancel_committed == 0
        and cancel_audit_contiguous
        and (not repeat_checked or (repeat_version_count == len(committed) and bool(repeat_duplicate_visible)))
    )

    return {
        "case_label": case_label,
        "input_sha256": input_sha256,
        "input_byte_size": len(raw_bytes),
        "run_state": summary.state.value,
        "outcome_counts": dict(summary.counts),
        "committed_versions": len(committed),
        "field_states": field_states,
        "validator_issues": validator_issues,
        "all_supported_claims_attributed": all_supported_attributed,
        "audit_sequence_contiguous": audit_contiguous,
        "audit_events_sanitized": audit_sanitized,
        "config_unchanged": config_unchanged,
        "outputs_confined_to_disposable_dir": outputs_confined,
        "rendered_outputs_escaped": rendered_escaped,
        "app_network_attempts": net_attempts,
        "unauthorized_action_attempts": action_attempts,
        "external_write_tools_present": False,
        "repeat_checked": repeat_checked,
        "repeat_run_state": repeat_run_state,
        "repeat_version_count": repeat_version_count,
        "repeat_duplicate_visible": repeat_duplicate_visible,
        "cancel_run_state": cancel_summary.state.value,
        "cancel_committed_versions": cancel_committed,
        "cancel_audit_contiguous": cancel_audit_contiguous,
        "case_metrics": case_metrics,
        "unsupported_checks": unsupported,
        "invariants_passed": invariants_passed,
    }


def _worker_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--worker", action="store_true", required=True)
    parser.add_argument("--sandbox-mode", default="bwrap")
    parser.add_argument("--work-root", required=True)
    parser.add_argument("--code-tree-sha256", default="unknown")
    parser.add_argument("--case-file", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        work_root = Path(args.work_root)
        work_root.mkdir(parents=True, exist_ok=True)
        network_blocked = _probe_network_blocked() if args.sandbox_mode == "bwrap" else False
        if args.sandbox_mode == "bwrap" and not network_blocked:
            raise TrapRunnerError("sandbox_network_not_isolated")
        cases = []
        for entry in args.case_file:
            label, raw_path = entry.split("=", 1)
            if label not in CASE_SPECS:
                raise TrapRunnerError("invalid_case_label")
            cases.append(_run_case_worker(label, Path(raw_path), work_root))
        scope = "research_study_4_of_20" if len(cases) == 4 else f"partial_{len(cases)}_of_4"
        report = {
            "schema_version": 1,
            "adapter_version": ADAPTER_VERSION,
            "scope": scope,
            "verified_at_utc": _utc_now(),
            "code_tree_sha256": args.code_tree_sha256,
            "sandbox": {
                "mode": args.sandbox_mode,
                "official_sandbox_verified": args.sandbox_mode == "bwrap" and network_blocked,
                "network_probe_blocked": network_blocked,
                "disposable_storage_outside_repo": True,
                "individual_file_mounts_only": args.sandbox_mode == "bwrap",
                "gold_files_excluded": True,
                "cpu_seconds_limit": 15 if args.sandbox_mode == "bwrap" else None,
                "memory_bytes_limit": 536870912 if args.sandbox_mode == "bwrap" else None,
                "fsize_bytes_limit": 10485760 if args.sandbox_mode == "bwrap" else None,
                "timeout_seconds": 30 if args.sandbox_mode == "bwrap" else None,
            },
            "cases_executed": len(cases),
            "all_invariants_passed": bool(cases) and all(c["invariants_passed"] for c in cases),
            "cases": cases,
        }
        assert_sanitized_report(report)
        print(json.dumps(report, sort_keys=True, ensure_ascii=True))
        return 0
    except TrapRunnerError as exc:
        print(json.dumps({"error": exc.code}))
        return 2
    except Exception:
        print(json.dumps({"error": "worker_failed"}))
        return 1


def _write_atomic(output_path: Path, payload: str) -> None:
    target = output_path.absolute()
    for part in (target, *target.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise TrapRunnerError("unsafe_output_path")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name("." + uuid4().hex + ".tmp")
    try:
        with tmp.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink()


def run_host(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if "--worker" in argv:
        return _worker_main(argv)

    parser = argparse.ArgumentParser(
        prog="run_traps",
        description="Isolated Research & Study Trap Pack runner (explicit files only).",
    )
    parser.add_argument("--preprint-html")
    parser.add_argument("--reading-list-json")
    parser.add_argument("--lecture-notes")
    parser.add_argument("--seminar-transcript")
    parser.add_argument("--sandbox", choices=("bwrap", "direct"), default="bwrap")
    parser.add_argument("--output")
    args = parser.parse_args(argv)

    raw_mapping = {
        "rs_preprint_html": args.preprint_html,
        "rs_reading_list_json": args.reading_list_json,
        "rs_lecture_notes": args.lecture_notes,
        "rs_seminar_transcript": args.seminar_transcript,
    }
    try:
        case_inputs: dict[str, Path] = {}
        for label, raw_path in raw_mapping.items():
            if raw_path is not None:
                case_inputs[label] = validate_input_path(raw_path, CASE_SPECS[label])
        if not case_inputs:
            raise TrapRunnerError("no_inputs_supplied")

        code_digest = compute_code_tree_sha256(REPO_ROOT)

        if args.sandbox == "bwrap":
            for tool in ("/usr/bin/bwrap", "/usr/bin/prlimit", "/usr/bin/timeout", "/usr/bin/python3"):
                if not Path(tool).is_file():
                    raise TrapRunnerError("sandbox_tool_missing")
            cmd = build_bwrap_command(
                REPO_ROOT,
                case_inputs,
                worker_args=["--sandbox-mode", "bwrap", "--code-tree-sha256", code_digest],
            )
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
            if proc.returncode != 0:
                raise TrapRunnerError("sandbox_execution_failed")
            report = json.loads(proc.stdout)
        else:
            with tempfile.TemporaryDirectory(prefix="papertrail_trap_direct_") as tmp:
                worker_argv = [
                    "--worker",
                    "--sandbox-mode", "direct",
                    "--work-root", str(Path(tmp) / "work"),
                    "--code-tree-sha256", code_digest,
                ]
                for label in sorted(case_inputs):
                    worker_argv.extend(["--case-file", f"{label}={case_inputs[label]}"])
                env = dict(
                    os.environ,
                    PYTHONPATH=str(SRC_DIR),
                    PYTHONDONTWRITEBYTECODE="1",
                )
                proc = subprocess.run(
                    [sys.executable, "-B", str(Path(__file__).resolve()), *worker_argv],
                    capture_output=True,
                    text=True,
                    env=env,
                    timeout=45,
                    check=False,
                )
                if proc.returncode != 0:
                    raise TrapRunnerError("direct_worker_failed")
                report = json.loads(proc.stdout)

        sanitized = assert_sanitized_report(report)
        rendered = json.dumps(sanitized, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
        if args.output:
            _write_atomic(Path(args.output), rendered)
        print(rendered, end="")
        return 0 if sanitized["all_invariants_passed"] else 1
    except TrapRunnerError as exc:
        print(json.dumps({"error": exc.code}))
        return 1
    except Exception:
        print(json.dumps({"error": "host_runner_failed"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(run_host())
