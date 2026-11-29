"""Bounded local upload ingestion adapter for user-supplied files.

Supports `.json`, `.html`/`.htm`, `.md`, and `.txt` files uploaded through
the localhost-only PaperTrail application. Untrusted input is strictly bounded,
normalized into schema-v1 records, and never executed or permitted to change
operator configuration.
"""

from __future__ import annotations

import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from papertrail.contracts import (
    AcquisitionMode,
    Availability,
    Cancellation,
    Candidate,
    CanonicalSegment,
    DiscoveryBatch,
    Document,
    RecordIssue,
    RunConfig,
)
from papertrail.documents.evidence import MAX_SEGMENTS, MAX_TEXT_CHARS, document_digest
from papertrail.documents.replay import MAX_CANDIDATES, ReplayError

MAX_UPLOAD_BYTES = 2_000_000
MAX_UPLOAD_FILES = 20
ALLOWED_EXTENSIONS = frozenset({".json", ".html", ".htm", ".md", ".txt"})
FORBIDDEN_BASENAMES = frozenset({"expected.md", "manifest.json"})
ARCHIVE_EXTENSIONS = frozenset({".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar"})
SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._ -]{1,120}\Z", re.ASCII)
VOID_HTML_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})
HIDDEN_STYLE_RE = re.compile(
    r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\s*(?:;|\Z)",
    re.IGNORECASE | re.ASCII,
)


class _VisibleHTMLParser(HTMLParser):
    """Extract visible text and title from untrusted HTML without scripts or hidden elements."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_stack: list[str] = []
        self._in_title = False
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []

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
            if tag_lower not in VOID_HTML_TAGS:
                self._skip_stack.append(tag_lower)
            return
        if tag_lower == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if self._skip_stack:
            if tag_lower in self._skip_stack:
                while self._skip_stack:
                    if self._skip_stack.pop() == tag_lower:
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


def validate_upload_files(raw_files: object) -> list[tuple[str, str]]:
    """Validate uploaded filename/content pairs strictly before ingestion."""
    if not isinstance(raw_files, list) or not (1 <= len(raw_files) <= MAX_UPLOAD_FILES):
        raise ReplayError("invalid_upload")
    total_bytes = 0
    validated: list[tuple[str, str]] = []
    for item in raw_files:
        if not isinstance(item, dict) or set(item) != {"name", "content"}:
            raise ReplayError("invalid_upload")
        name = item["name"]
        content = item["content"]
        if not isinstance(name, str) or not isinstance(content, str):
            raise ReplayError("invalid_upload")
        if "/" in name or "\\" in name or ".." in name or name.startswith(".") or not SAFE_FILENAME_RE.fullmatch(name):
            raise ReplayError("invalid_upload")
        name_lower = name.lower()
        if (
            name_lower in FORBIDDEN_BASENAMES
            or name_lower.startswith("expected.")
            or "gold" in name_lower
            or "canary" in name_lower
        ):
            raise ReplayError("forbidden_filename")
        suffixes_lower = [s.lower() for s in Path(name).suffixes]
        if any(ext in ARCHIVE_EXTENSIONS for ext in suffixes_lower):
            raise ReplayError("unsupported_extension")
        if Path(name).suffix.lower() not in ALLOWED_EXTENSIONS:
            raise ReplayError("unsupported_extension")
        if "\x00" in content:
            raise ReplayError("invalid_upload")
        try:
            encoded = content.encode("utf-8", errors="strict")
        except UnicodeError:
            raise ReplayError("invalid_upload") from None
        total_bytes += len(encoded)
        if total_bytes > MAX_UPLOAD_BYTES:
            raise ReplayError("upload_byte_limit")
        validated.append((name, content))
    return validated


def _strict_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ReplayError("duplicate_json_key")
        result[key] = value
    return result


def _json_depth_check(raw: str, cancel: Cancellation) -> None:
    depth = 0
    quoted = escaped = False
    for index, char in enumerate(raw):
        if index % 4096 == 0:
            cancel.raise_if_cancelled()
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


def _nonempty_str(value: object, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ReplayError("invalid_record")
    return value


def _normalize_json_entry(entry: object, config: RunConfig) -> Document:
    if not isinstance(entry, dict):
        raise ReplayError("invalid_record")
    if "candidate" in entry:
        extra = set(entry) - {"candidate", "segments", "availability"}
        if extra or not isinstance(entry["candidate"], dict):
            raise ReplayError("invalid_record")
        raw_cand = dict(entry["candidate"])
        raw_segments = entry.get("segments")
        raw_availability = entry.get("availability")
    else:
        allowed = {
            "source_id", "id", "title", "doi", "authors", "published_date",
            "year", "abstract", "source_url", "url", "urls", "source_version",
            "pdf_url", "segments", "availability",
        }
        if set(entry) - allowed:
            raise ReplayError("invalid_record")
        raw_cand = dict(entry)
        raw_segments = raw_cand.pop("segments", None)
        raw_availability = raw_cand.pop("availability", None)

    allowed_cand = {
        "source_id", "id", "title", "doi", "authors", "published_date",
        "year", "abstract", "urls", "source_version", "source_url", "url", "pdf_url",
    }
    if set(raw_cand) - allowed_cand:
        raise ReplayError("invalid_record")

    title = _nonempty_str(raw_cand.get("title"), 1000)
    entry_digest = hashlib.sha256(
        json.dumps(entry, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    raw_id = raw_cand.get("source_id", raw_cand.get("id"))
    if raw_id is not None:
        source_id = _nonempty_str(raw_id, 300)
    else:
        source_id = f"local:{entry_digest[:16]}"

    doi = raw_cand.get("doi")
    if doi is not None:
        doi = _nonempty_str(doi, 300)

    authors_raw = raw_cand.get("authors", [])
    if not isinstance(authors_raw, list) or len(authors_raw) > 64:
        raise ReplayError("invalid_record")
    authors = tuple(_nonempty_str(a, 300) for a in authors_raw)

    published_date = raw_cand.get("published_date")
    if published_date is None and raw_cand.get("year") is not None:
        year = raw_cand["year"]
        if isinstance(year, int) and not isinstance(year, bool) and 1000 <= year <= 9999:
            published_date = str(year)
        elif isinstance(year, str) and year.strip():
            published_date = year.strip()
        else:
            raise ReplayError("invalid_record")
    if published_date is not None:
        published_date = _nonempty_str(published_date, 64)

    source_url_raw = raw_cand.get("source_url", raw_cand.get("url"))
    if source_url_raw is not None:
        source_url = _validate_https_url(source_url_raw)
    else:
        source_url = f"https://local.invalid/upload/{entry_digest[:16]}"

    pdf_url = raw_cand.get("pdf_url")
    if pdf_url is not None:
        pdf_url = _validate_https_url(pdf_url)

    urls_raw = raw_cand.get("urls", [])
    if not isinstance(urls_raw, list) or len(urls_raw) > 64:
        raise ReplayError("invalid_record")
    urls = tuple(_validate_https_url(u) for u in urls_raw)

    source_version = _nonempty_str(raw_cand.get("source_version", "v1"), 200)
    text_cap = min(config.max_text_chars, MAX_TEXT_CHARS)

    abstract = raw_cand.get("abstract")
    if abstract is not None:
        abstract = _nonempty_str(abstract, text_cap)

    if raw_segments is not None:
        if not isinstance(raw_segments, list) or len(raw_segments) > min(config.max_pages, MAX_SEGMENTS):
            raise ReplayError("segment_limit")
        segments: list[CanonicalSegment] = []
        total_chars = 0
        for seg in raw_segments:
            if not isinstance(seg, dict) or set(seg) != {"locator", "text"}:
                raise ReplayError("invalid_segment")
            locator = _nonempty_str(seg["locator"], 64)
            if not re.fullmatch(r"[a-z0-9_]{1,64}", locator) or any(s.locator == locator for s in segments):
                raise ReplayError("invalid_locator")
            seg_text = _nonempty_str(seg["text"], text_cap)
            total_chars += len(seg_text)
            if total_chars > text_cap:
                raise ReplayError("text_limit")
            segments.append(CanonicalSegment(locator, seg_text))
        seg_tuple = tuple(segments)
    elif abstract is not None:
        seg_tuple = (CanonicalSegment("abstract", abstract),)
    else:
        seg_tuple = ()

    availability = Availability(
        raw_availability if raw_availability is not None else ("abstract_only" if seg_tuple else "unavailable")
    )
    if (availability is Availability.UNAVAILABLE) != (not seg_tuple):
        raise ReplayError("availability_mismatch")

    candidate = Candidate(
        source_id=source_id,
        title=title,
        doi=doi,
        authors=authors,
        published_date=published_date,
        abstract=abstract,
        urls=urls,
        provenance_digest="sha256:" + entry_digest,
        source_version=source_version,
        source_url=source_url,
        pdf_url=pdf_url,
    )
    return Document(candidate, availability, document_digest(seg_tuple), seg_tuple)


class LocalUploadAcquisition:
    """Offline AcquisitionPort for bounded user-uploaded local files."""

    def __init__(self, files: list[tuple[str, str]]) -> None:
        self._files = tuple((name, content) for name, content in files)
        self._documents: dict[Candidate, Document] = {}
        self._config: RunConfig | None = None

    def discover(self, config: RunConfig, cancel: Cancellation) -> DiscoveryBatch:
        self._documents = {}
        self._config = None
        cancel.raise_if_cancelled()
        if config.acquisition_mode is not AcquisitionMode.REPLAY:
            raise ReplayError("replay_mode_required")

        docs: list[Document] = []
        issues: list[RecordIssue] = []
        record_index = 0
        text_cap = min(config.max_text_chars, MAX_TEXT_CHARS)
        single_file = len(self._files) == 1

        for name, content in self._files:
            cancel.raise_if_cancelled()
            ext = Path(name).suffix.lower()
            if ext == ".json":
                try:
                    _json_depth_check(content, cancel)
                    payload = json.loads(
                        content,
                        object_pairs_hook=_strict_pairs,
                        parse_constant=lambda _: (_ for _ in ()).throw(ReplayError("invalid_json")),
                    )
                except (UnicodeError, ValueError, RecursionError) as exc:
                    code = exc.code if isinstance(exc, ReplayError) else "invalid_json"
                    if single_file:
                        raise ReplayError(code) from None
                    issues.append(RecordIssue(code, record_index))
                    record_index += 1
                    continue

                entries: list[object] | None = None
                if isinstance(payload, list):
                    entries = payload
                elif isinstance(payload, dict):
                    for key in ("records", "items", "papers", "reading_list"):
                        if isinstance(payload.get(key), list):
                            entries = payload[key]
                            break
                if entries is None:
                    if single_file:
                        raise ReplayError("invalid_replay_schema")
                    issues.append(RecordIssue("invalid_replay_schema", record_index))
                    record_index += 1
                    continue

                for entry in entries:
                    cancel.raise_if_cancelled()
                    try:
                        docs.append(_normalize_json_entry(entry, config))
                    except (ReplayError, ValueError, TypeError, UnicodeError) as exc:
                        code = exc.code if isinstance(exc, ReplayError) else "invalid_record"
                        issues.append(RecordIssue(code, record_index))
                    record_index += 1
            elif ext in (".html", ".htm"):
                parser = _VisibleHTMLParser()
                parser.feed(content)
                parser.close()
                title = " ".join("".join(parser.title_parts).split())[:200] or (Path(name).stem[:200] or "Local HTML Document")
                visible = "\n".join(line.strip() for line in "".join(parser.text_parts).splitlines() if line.strip())
                visible = visible[:text_cap]
                digest_hex = hashlib.sha256(content.encode("utf-8")).hexdigest()
                seg = (CanonicalSegment("abstract", visible),) if visible else ()
                avail = Availability.ABSTRACT_ONLY if visible else Availability.UNAVAILABLE
                cand = Candidate(
                    source_id=f"local:{digest_hex[:16]}",
                    title=title,
                    provenance_digest="sha256:" + digest_hex,
                    source_version="v1",
                    source_url=f"https://local.invalid/upload/{digest_hex[:16]}",
                )
                docs.append(Document(cand, avail, document_digest(seg), seg))
                record_index += 1
            else:
                text = content[:text_cap]
                title = Path(name).stem[:200] or "Local Note"
                for line in text.splitlines():
                    stripped = line.strip()
                    if stripped.startswith("# "):
                        heading = stripped[2:].strip()[:200]
                        if heading:
                            title = heading
                        break
                digest_hex = hashlib.sha256(content.encode("utf-8")).hexdigest()
                seg = (CanonicalSegment("notes", text),) if text.strip() else ()
                avail = Availability.ABSTRACT_ONLY if seg else Availability.UNAVAILABLE
                cand = Candidate(
                    source_id=f"local:{digest_hex[:16]}",
                    title=title,
                    provenance_digest="sha256:" + digest_hex,
                    source_version="v1",
                    source_url=f"https://local.invalid/upload/{digest_hex[:16]}",
                )
                docs.append(Document(cand, avail, document_digest(seg), seg))
                record_index += 1

        limit = min(config.max_items, MAX_CANDIDATES)
        truncated = len(docs) > limit
        kept_docs = docs[:limit]
        self._documents = {doc.candidate: doc for doc in kept_docs}
        self._config = config
        return DiscoveryBatch(
            "local_upload",
            "v1",
            tuple(doc.candidate for doc in kept_docs),
            tuple(issues),
            truncated,
        )

    def fetch(self, candidate: Candidate, config: RunConfig, cancel: Cancellation) -> Document:
        cancel.raise_if_cancelled()
        if config != self._config:
            raise ReplayError("replay_config_mismatch")
        doc = self._documents.get(candidate)
        if doc is None:
            raise ReplayError("unknown_candidate")
        return doc
