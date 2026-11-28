"""Hardened localhost-only HTTP server for PaperTrail local workbench and API."""

from __future__ import annotations

from dataclasses import replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path, PurePosixPath
import re
import threading
import tomllib
from urllib.parse import urlsplit

from . import __version__
from .contracts import AcquisitionMode, CancelToken, RunConfig
from .documents.evidence import EvidenceValidator, FIELDS
from .documents.ingest import LocalUploadAcquisition, MAX_UPLOAD_BYTES, validate_upload_files
from .documents.model_adapter import select_extractor
from .documents.replay import MAX_CANDIDATES, ReplayAcquisition, ReplayError
from .workflow import SQLiteStore, run_once

ROOT = Path(__file__).resolve().parents[2]
ALLOWED_HOSTS = frozenset({"127.0.0.1"})
STATIC_MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
}
BOUNDS = {
    "max_items",
    "max_bytes",
    "max_pages",
    "max_text_chars",
    "timeout_seconds",
    "deadline_seconds",
}
MAX_POST_BYTES = 4096
RUN_ID_RE = re.compile(r"[a-f0-9]{32}\Z", re.ASCII)
CSP_HEADER = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; "
    "base-uri 'none'; form-action 'self'"
)


def _check_no_links(path: Path) -> None:
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError("unsafe_path")


def _confined(value: str | Path, root: Path = ROOT) -> Path:
    path = Path(value).absolute()
    _check_no_links(path)
    resolved = path.resolve()
    root_resolved = root.resolve()
    if not resolved.is_relative_to(root_resolved) or resolved == root_resolved:
        raise ValueError("unsafe_path")
    return resolved


def _load_replay_config(config_path: Path, state_dir: Path) -> RunConfig:
    path = _confined(config_path, ROOT)
    with path.open("rb") as stream:
        raw = stream.read(65_537)
    if len(raw) > 65_536:
        raise ValueError("config_limit")
    values = tomllib.loads(raw.decode("utf-8"))
    allowed = BOUNDS | {"topic", "query", "acquisition_mode", "extraction_mode", "adapter"}
    if set(values) - allowed:
        raise ValueError("invalid_config")
    mode = values.pop("acquisition_mode", "replay")
    if mode != "replay":
        raise ValueError("unsupported_mode")
    values.setdefault("max_items", 4)
    config = RunConfig(
        **values,
        state_root=state_dir,
        acquisition_mode=AcquisitionMode.REPLAY,
    )
    select_extractor(config)
    return config


def _summary_dict(summary) -> dict:
    return {
        "run_id": summary.run_id,
        "state": summary.state.value,
        "acquisition_mode": summary.acquisition_mode.value,
        "extraction_mode": summary.extraction_mode.value,
        "started_at": summary.started_at,
        "finished_at": summary.finished_at,
        "counts": dict(summary.counts),
        "issues": [issue.code for issue in summary.issues],
        "truncated": summary.truncated,
        "incomplete": summary.finished_at is None,
    }


def _outcome_dict(outcome) -> dict:
    return {
        "record_id": outcome.record_id,
        "state": outcome.state.value,
        "reason_code": outcome.reason_code,
        "identity_state": outcome.identity.state.value if outcome.identity else None,
        "identity_reason_code": outcome.identity.reason_code if outcome.identity else None,
    }


def _event_dict(event) -> dict:
    return {
        "sequence": event.sequence,
        "timestamp": event.timestamp,
        "code": event.code,
        "metrics": dict(event.metrics),
    }


def _library_entry_dict(row: dict) -> dict:
    candidate = json.loads(row["candidate"])
    document = json.loads(row["document"])
    extraction = json.loads(row["extraction"])
    run_cfg = json.loads(row["run_config"])
    fields_out = {}
    for name in FIELDS:
        fe = extraction[name]
        fields_out[name] = {
            "state": fe["state"],
            "reason": fe.get("reason"),
            "spans": [
                {
                    "locator": sp["locator"],
                    "start": sp["start"],
                    "end": sp["end"],
                    "quote": sp["quote"],
                    "document_digest": sp["document_digest"],
                }
                for sp in fe.get("spans", [])
            ],
        }
    return {
        "paper_key": row["paper_key"],
        "source_id": candidate["source_id"],
        "source_version": row["source_version"],
        "run_id": row["run_id"],
        "title": candidate["title"],
        "doi": candidate.get("doi"),
        "authors": candidate.get("authors", []),
        "published_date": candidate.get("published_date"),
        "source_url": candidate.get("source_url"),
        "availability": document["availability"],
        "acquisition_mode": run_cfg.get("acquisition_mode"),
        "extraction_mode": extraction["mode"],
        "extraction_version": extraction["version"],
        "fallback_reason": extraction.get("fallback_reason"),
        "fields": fields_out,
    }


def _safe_static_path(web_root: Path, url_path: str) -> Path | None:
    if "\\" in url_path or "\x00" in url_path:
        raise PermissionError("unsafe_static_path")
    rel = url_path.lstrip("/")
    if not rel:
        rel = "index.html"
    posix = PurePosixPath(rel)
    if posix.is_absolute() or ".." in posix.parts:
        raise PermissionError("unsafe_static_path")
    for part in posix.parts:
        if not part or part.startswith(".") or part.startswith("_"):
            raise PermissionError("forbidden_static_path")
    if posix.suffix.lower() not in STATIC_MIME:
        return None
    candidate = web_root / Path(*posix.parts)
    _check_no_links(candidate)
    resolved = candidate.resolve()
    if not resolved.is_relative_to(web_root.resolve()):
        raise PermissionError("unsafe_static_path")
    if not resolved.is_file():
        return None
    return resolved


def create_server(
    web_root: str | Path,
    config_path: str | Path,
    state_dir: str | Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> ThreadingHTTPServer:
    """Create a hardened loopback-only server for the local PaperTrail app."""
    if host not in ALLOWED_HOSTS:
        raise ValueError("loopback_host_required")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("invalid_port")

    confined_web = _confined(web_root, ROOT)
    confined_cfg = _confined(config_path, ROOT)
    confined_state = _confined(state_dir, ROOT)
    _load_replay_config(confined_cfg, confined_state)
    fixture_dir = _confined(ROOT / "fixtures" / "demo", ROOT)
    run_lock = threading.Lock()

    class PaperTrailHandler(BaseHTTPRequestHandler):
        server_version = "PaperTrailLocal/1.0"
        sys_version = ""

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _send_security_headers(self, *, is_api: bool) -> None:
            self.send_header("Content-Security-Policy", CSP_HEADER)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            if is_api:
                self.send_header("Cache-Control", "no-store")

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, sort_keys=True, ensure_ascii=True).encode("utf-8")
            self.send_response(status)
            self._send_security_headers(is_api=True)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(
            self,
            status: int,
            content_type: str,
            body: bytes,
            *,
            is_api: bool,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            self.send_response(status)
            self._send_security_headers(is_api=is_api)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _db_exists(self) -> bool:
            db = confined_state / "papertrail.sqlite3"
            _check_no_links(db)
            return db.is_file()

        def _check_local_origin(self) -> bool:
            if self.headers.get("X-PaperTrail-Local") != "1":
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden_request"})
                return False
            origin = self.headers.get("Origin")
            actual_port = self.server.server_port
            allowed_origins = {f"http://127.0.0.1:{actual_port}", f"http://localhost:{actual_port}"}
            if origin is not None and origin not in allowed_origins:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden_origin"})
                return False
            return True

        def _read_bounded_body(self, max_bytes: int) -> bytes | None:
            raw_len = self.headers.get("Content-Length")
            if raw_len is None:
                return b""
            try:
                length = int(raw_len)
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_content_length"})
                return None
            if length < 0 or length > max_bytes:
                self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "payload_too_large"})
                return None
            return self.rfile.read(length) if length else b""

        def do_GET(self) -> None:  # noqa: N802
            path = urlsplit(self.path).path
            try:
                if path == "/api/health":
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "mode": "local_interactive",
                            "live_discovery_enabled": False,
                            "replay_enabled": True,
                            "upload_enabled": True,
                            "version": __version__,
                            "host": "127.0.0.1",
                        },
                    )
                    return

                if path == "/api/snapshot":
                    snap_file = _safe_static_path(confined_web, "/data/snapshot.json")
                    if snap_file is None:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "snapshot_not_found"})
                        return
                    self._send_bytes(
                        HTTPStatus.OK,
                        "application/json; charset=utf-8",
                        snap_file.read_bytes(),
                        is_api=True,
                    )
                    return

                if path == "/api/library":
                    if not self._check_local_origin():
                        return
                    if not self._db_exists():
                        self._send_json(HTTPStatus.OK, {"papers": [], "canonical_versions_total": 0})
                        return
                    store = SQLiteStore(confined_state)
                    papers = [_library_entry_dict(r) for r in store.committed_records()]
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "papers": papers,
                            "canonical_versions_total": store.version_count(),
                        },
                    )
                    return

                if path == "/api/library/export":
                    if not self._check_local_origin():
                        return
                    reading_path = confined_state / "reading-list.md"
                    _check_no_links(reading_path)
                    if not reading_path.is_file() or not reading_path.resolve().is_relative_to(confined_state):
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "reading_list_not_found"})
                        return
                    self._send_bytes(
                        HTTPStatus.OK,
                        "text/markdown; charset=utf-8",
                        reading_path.read_bytes(),
                        is_api=True,
                        extra_headers={"Content-Disposition": 'attachment; filename="reading-list.md"'},
                    )
                    return

                if path == "/api/runs":
                    if not self._db_exists():
                        self._send_json(HTTPStatus.OK, {"runs": [], "canonical_versions_total": 0})
                        return
                    store = SQLiteStore(confined_state)
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "runs": [_summary_dict(s) for s in store.list_runs()],
                            "canonical_versions_total": store.version_count(),
                        },
                    )
                    return

                if path.startswith("/api/runs/"):
                    run_id = path[len("/api/runs/"):]
                    if not RUN_ID_RE.fullmatch(run_id):
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_run_id"})
                        return
                    if not self._db_exists():
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown_run"})
                        return
                    store = SQLiteStore(confined_state)
                    try:
                        summary = store.get_summary(run_id)
                    except KeyError:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown_run"})
                        return
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "summary": _summary_dict(summary),
                            "outcomes": [_outcome_dict(o) for o in store.get_outcomes(run_id)],
                            "events": [_event_dict(e) for e in store.get_events(run_id)],
                            "canonical_versions_total": store.version_count(),
                        },
                    )
                    return

                if path.startswith("/api/"):
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                    return

                static_file = _safe_static_path(confined_web, path)
                if static_file is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                    return
                mime = STATIC_MIME[static_file.suffix.lower()]
                self._send_bytes(HTTPStatus.OK, mime, static_file.read_bytes(), is_api=False)
            except PermissionError:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden_path"})
            except Exception:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "operation_failed"})

        def do_POST(self) -> None:  # noqa: N802
            path = urlsplit(self.path).path
            try:
                if not self._check_local_origin():
                    return

                if path == "/api/runs/replay":
                    if self._read_bounded_body(MAX_POST_BYTES) is None:
                        return
                    if not run_lock.acquire(blocking=False):
                        self._send_json(HTTPStatus.CONFLICT, {"error": "run_active"})
                        return
                    try:
                        cfg = _load_replay_config(confined_cfg, confined_state)
                        store = SQLiteStore(confined_state)
                        summary = run_once(
                            cfg,
                            ReplayAcquisition(fixture_dir),
                            select_extractor(cfg),
                            EvidenceValidator(),
                            store,
                            CancelToken(),
                        )
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "summary": _summary_dict(summary),
                                "outcomes": [_outcome_dict(o) for o in store.get_outcomes(summary.run_id)],
                                "events": [_event_dict(e) for e in store.get_events(summary.run_id)],
                                "canonical_versions_total": store.version_count(),
                            },
                        )
                    finally:
                        run_lock.release()
                    return

                if path == "/api/runs/upload":
                    raw_body = self._read_bounded_body(MAX_UPLOAD_BYTES)
                    if raw_body is None:
                        return
                    try:
                        payload = json.loads(raw_body.decode("utf-8", errors="strict"))
                    except (UnicodeError, ValueError):
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
                        return
                    if not isinstance(payload, dict) or set(payload) != {"files"}:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_upload"})
                        return
                    try:
                        validated_files = validate_upload_files(payload["files"])
                    except ReplayError as exc:
                        status = (
                            HTTPStatus.REQUEST_ENTITY_TOO_LARGE
                            if exc.code == "upload_byte_limit"
                            else HTTPStatus.BAD_REQUEST
                        )
                        self._send_json(status, {"error": exc.code})
                        return

                    if not run_lock.acquire(blocking=False):
                        self._send_json(HTTPStatus.CONFLICT, {"error": "run_active"})
                        return
                    try:
                        cfg = _load_replay_config(confined_cfg, confined_state)
                        cfg = replace(cfg, max_items=max(cfg.max_items, MAX_CANDIDATES))
                        store = SQLiteStore(confined_state)
                        summary = run_once(
                            cfg,
                            LocalUploadAcquisition(validated_files),
                            select_extractor(cfg),
                            EvidenceValidator(),
                            store,
                            CancelToken(),
                        )
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "summary": _summary_dict(summary),
                                "outcomes": [_outcome_dict(o) for o in store.get_outcomes(summary.run_id)],
                                "events": [_event_dict(e) for e in store.get_events(summary.run_id)],
                                "canonical_versions_total": store.version_count(),
                            },
                        )
                    finally:
                        run_lock.release()
                    return

                if path.startswith("/api/runs/") and path.endswith("/stop"):
                    if self._read_bounded_body(MAX_POST_BYTES) is None:
                        return
                    run_id = path[len("/api/runs/"):-len("/stop")]
                    if not RUN_ID_RE.fullmatch(run_id):
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_run_id"})
                        return
                    if not self._db_exists():
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown_run"})
                        return
                    store = SQLiteStore(confined_state)
                    try:
                        accepted = store.request_stop(run_id)
                        summary = store.get_summary(run_id)
                    except KeyError:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown_run"})
                        return
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "run_id": run_id,
                            "stop_requested": accepted,
                            "state": summary.state.value,
                        },
                    )
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            except Exception:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "operation_failed"})

    return ThreadingHTTPServer((host, port), PaperTrailHandler)
