"""Autonomous bounded inbox watcher with durable stop / kill switch."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import stat
import threading
from uuid import uuid4

from papertrail.contracts import (
    AcquisitionMode,
    CancelToken,
    CancelledError,
    ExtractionMode,
    RunConfig,
)
from papertrail.documents.evidence import EvidenceValidator
from papertrail.documents.ingest import (
    ALLOWED_EXTENSIONS,
    ARCHIVE_EXTENSIONS,
    FORBIDDEN_BASENAMES,
    LocalUploadAcquisition,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_FILES,
    SAFE_FILENAME_RE,
    validate_upload_files,
)
from papertrail.documents.model_adapter import select_extractor
from papertrail.documents.openai_transport import build_openai_transports
from papertrail.documents.replay import MAX_CANDIDATES
from papertrail.workflow.runner import run_once
from papertrail.workflow.store import SQLiteStore


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _check_no_links(path: Path) -> None:
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError("unsafe_path")


class InboxWatcher:
    """Autonomous background agent watching a confined inbox directory."""

    def __init__(
        self,
        inbox_dir: Path,
        config_loader,
        state_dir: Path,
        run_lock: threading.Lock | None = None,
        transports_provider=None,
    ) -> None:
        self.state_dir = Path(state_dir).absolute()
        _check_no_links(self.state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_dir = self.state_dir.resolve()

        inbox_abs = Path(inbox_dir).absolute()
        _check_no_links(inbox_abs)
        inbox_abs.mkdir(parents=True, exist_ok=True)
        inbox_resolved = inbox_abs.resolve()
        if not inbox_resolved.is_relative_to(self.state_dir):
            raise ValueError("inbox_outside_state_dir")
        self.inbox_dir = inbox_resolved

        self._config_loader = config_loader
        self._run_lock = run_lock or threading.Lock()
        self._transports_provider = transports_provider or build_openai_transports

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._state = "idle"
        self._extraction_mode = ExtractionMode.DETERMINISTIC
        self._interval_seconds = 3.0
        self._cycles = 0
        self._files_processed = 0
        self._last_run_id: str | None = None
        self._last_run_state: str | None = None
        self._last_cycle_at_utc: str | None = None
        self._last_error_code: str | None = None
        self._recent_cycles: list[dict] = []
        self._processed_hashes: dict[str, str] = {}
        self._active_cancel: CancelToken | None = None

    def _scan_new_files(self) -> list[tuple[str, str, str]]:
        _check_no_links(self.inbox_dir)
        if not self.inbox_dir.is_dir():
            return []
        collected: list[tuple[str, str, str]] = []
        total_bytes = 0
        for child in sorted(self.inbox_dir.iterdir(), key=lambda p: p.name):
            name = child.name
            if (
                name.startswith(".")
                or not SAFE_FILENAME_RE.fullmatch(name)
                or "/" in name
                or "\\" in name
                or ".." in name
            ):
                continue
            name_lower = name.lower()
            if (
                name_lower in FORBIDDEN_BASENAMES
                or name_lower.startswith("expected.")
                or "gold" in name_lower
                or "canary" in name_lower
            ):
                continue
            if any(ext in ARCHIVE_EXTENSIONS for ext in (s.lower() for s in child.suffixes)):
                continue
            if child.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue
            try:
                if child.is_symlink() or getattr(child, "is_junction", lambda: False)():
                    continue
                st = child.lstat()
                if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
                    continue
                if st.st_size > MAX_UPLOAD_BYTES:
                    continue
                raw = child.read_bytes()
            except OSError:
                continue
            if len(raw) > MAX_UPLOAD_BYTES or b"\x00" in raw:
                continue
            digest = hashlib.sha256(raw).hexdigest()
            if self._processed_hashes.get(name) == digest:
                continue
            try:
                text = raw.decode("utf-8", errors="strict")
            except UnicodeError:
                continue
            if total_bytes + len(raw) > MAX_UPLOAD_BYTES:
                break
            total_bytes += len(raw)
            collected.append((name, text, digest))
            if len(collected) >= MAX_UPLOAD_FILES:
                break
        return collected

    def run_cycle(self, extraction_mode: ExtractionMode | None = None) -> dict | None:
        """Poll inbox once and process any newly arrived or changed valid files."""
        mode = extraction_mode or self._extraction_mode
        if self._stop_event.is_set():
            return None
        discovered = self._scan_new_files()
        with self._lock:
            self._cycles += 1
            cycle_num = self._cycles
            self._last_cycle_at_utc = _utc_now()
        if not discovered:
            return None

        if not self._run_lock.acquire(blocking=False):
            return None
        cancel = CancelToken()
        with self._lock:
            self._state = "processing"
            self._active_cancel = cancel
            self._last_error_code = None

        cycle_record: dict | None = None
        try:
            validated = validate_upload_files(
                [{"name": name, "content": text} for name, text, _ in discovered]
            )
            cfg: RunConfig = self._config_loader()
            cfg = replace(
                cfg,
                acquisition_mode=AcquisitionMode.REPLAY,
                extraction_mode=mode,
                adapter="openai" if mode is ExtractionMode.MODEL_ASSISTED else None,
                max_items=max(cfg.max_items, MAX_CANDIDATES),
                timeout_seconds=max(cfg.timeout_seconds, 25.0) if mode is ExtractionMode.MODEL_ASSISTED else cfg.timeout_seconds,
                deadline_seconds=max(cfg.deadline_seconds, 60.0) if mode is ExtractionMode.MODEL_ASSISTED else cfg.deadline_seconds,
            )
            transports = self._transports_provider() if mode is ExtractionMode.MODEL_ASSISTED else None
            store = SQLiteStore(self.state_dir)
            summary = run_once(
                cfg,
                LocalUploadAcquisition(validated),
                select_extractor(cfg, transports),
                EvidenceValidator(),
                store,
                cancel,
            )
            with self._lock:
                for name, _, digest in discovered:
                    self._processed_hashes[name] = digest
                self._files_processed += len(discovered)
                self._last_run_id = summary.run_id
                self._last_run_state = summary.state.value
                cycle_record = {
                    "cycle": cycle_num,
                    "timestamp_utc": self._last_cycle_at_utc,
                    "files_count": len(discovered),
                    "run_id": summary.run_id,
                    "run_state": summary.state.value,
                    "counts": dict(summary.counts),
                }
                self._recent_cycles = (self._recent_cycles + [cycle_record])[-10:]
        except CancelledError:
            with self._lock:
                self._last_error_code = "cancelled"
        except Exception:
            with self._lock:
                self._last_error_code = "watcher_cycle_failed"
        finally:
            self._run_lock.release()
            with self._lock:
                self._active_cancel = None
                if not self._stop_event.is_set() and self._state == "processing":
                    self._state = "watching"
        return cycle_record

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            self._wake_event.clear()
            self.run_cycle()
            if self._stop_event.is_set():
                break
            self._wake_event.wait(self._interval_seconds)
        with self._lock:
            self._state = "stopped"

    def stage_files(self, validated_files: list[tuple[str, str]]) -> dict:
        """Atomically stage validated local files into the confined inbox directory."""
        _check_no_links(self.inbox_dir)
        self.inbox_dir.mkdir(parents=True, exist_ok=True)
        staged_names: list[str] = []
        for name, content in validated_files:
            target = (self.inbox_dir / name).absolute()
            _check_no_links(target)
            resolved = target.resolve()
            if not resolved.is_relative_to(self.inbox_dir) or resolved.parent != self.inbox_dir:
                raise ValueError("unsafe_inbox_target")
            tmp_path = self.inbox_dir / f".stage_{uuid4().hex}.tmp"
            try:
                tmp_path.write_bytes(content.encode("utf-8", errors="strict"))
                os.replace(tmp_path, target)
            except Exception:
                try:
                    if tmp_path.exists():
                        tmp_path.unlink()
                except OSError:
                    pass
                raise
            staged_names.append(name)
        with self._lock:
            for name in staged_names:
                self._processed_hashes.pop(name, None)
        self._wake_event.set()
        return {"staged_count": len(staged_names), "staged_files": staged_names}

    def start(
        self,
        *,
        extraction_mode: ExtractionMode = ExtractionMode.DETERMINISTIC,
        interval_seconds: float = 3.0,
    ) -> dict:
        if (
            isinstance(interval_seconds, bool)
            or not isinstance(interval_seconds, (int, float))
            or not (1.0 <= float(interval_seconds) <= 300.0)
        ):
            raise ValueError("invalid_interval")
        mode = ExtractionMode(extraction_mode)
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                self._extraction_mode = mode
                self._interval_seconds = float(interval_seconds)
                self._wake_event.set()
                return self.status_unlocked()
            self._stop_event.clear()
            self._wake_event.clear()
            self._extraction_mode = mode
            self._interval_seconds = float(interval_seconds)
            self._state = "watching"
            self._last_error_code = None
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
            return self.status_unlocked()

    def stop(self) -> dict:
        """Immediately signal watcher stop and cancel any in-flight SQLite run."""
        self._stop_event.set()
        self._wake_event.set()
        with self._lock:
            cancel = self._active_cancel
            thread = self._thread
        if cancel is not None:
            cancel.cancel()
        db_file = self.state_dir / "papertrail.sqlite3"
        if db_file.is_file():
            try:
                store = SQLiteStore(self.state_dir)
                active_id = store.active_run_id()
                if active_id:
                    store.request_stop(active_id)
            except Exception:
                pass
        if thread is not None and thread.is_alive() and threading.current_thread() is not thread:
            thread.join(timeout=2.0)
        with self._lock:
            self._state = "stopped"
            self._thread = None
            return self.status_unlocked()

    def status_unlocked(self) -> dict:
        try:
            inbox_rel = str(self.inbox_dir.relative_to(self.state_dir))
        except ValueError:
            inbox_rel = "inbox"
        return {
            "state": self._state,
            "extraction_mode": self._extraction_mode.value,
            "interval_seconds": self._interval_seconds,
            "inbox_dir": inbox_rel,
            "cycles": self._cycles,
            "files_processed": self._files_processed,
            "last_run_id": self._last_run_id,
            "last_run_state": self._last_run_state,
            "last_cycle_at_utc": self._last_cycle_at_utc,
            "last_error_code": self._last_error_code,
            "recent_cycles": list(self._recent_cycles),
        }

    def status(self) -> dict:
        with self._lock:
            return self.status_unlocked()

    def clear_history(self) -> None:
        """Reset cached inbox file digests and recent cycle stats after workspace reset."""
        with self._lock:
            self._processed_hashes.clear()
            self._files_processed = 0
            self._last_run_id = None
            self._last_run_state = None
            self._last_error_code = None
            self._recent_cycles = []
