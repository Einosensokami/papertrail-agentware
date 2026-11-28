"""Bounded offline replay; never follows document URLs or path references.

ReplayAcquisition(root, filename='replay.json') takes a trusted operator-selected
directory and a direct-child basename. Strict UTF-8 JSON format:
{"schema_version": 1, "records": [
  {"candidate": {"source_id": "synthetic:1", "title": "Example",
                 "source_url": "https://example.test/paper"},
   "availability": "abstract_only",
   "segments": [{"locator": "abstract", "text": "Original synthetic text"}]}
]}
Segments default to candidate.abstract, or unavailable if absent. Digests are
computed locally. The caller owns fixture rights/provenance and replay labeling.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit

from papertrail.contracts import (
    AcquisitionMode, Availability, Candidate, CanonicalSegment, DiscoveryBatch,
    Document, RecordIssue, RunConfig, Cancellation,
)
from papertrail.documents.evidence import document_digest, MAX_SEGMENTS, MAX_TEXT_CHARS

MAX_FILE_BYTES = 2_000_000
MAX_CANDIDATES = 100


class ReplayError(ValueError):
    """Sanitized failure with a bounded code suitable for audit output."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ReplayError("invalid_record")
    return value


def _url(value):
    _text(value, 2000)
    if any(ord(c) <= 32 or ord(c) == 127 for c in value):
        raise ReplayError("invalid_url")
    try:
        parsed = urlsplit(value)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.port not in (None, 443)):
            raise ValueError
    except ValueError:
        raise ReplayError("invalid_url") from None
    return value


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReplayError("duplicate_json_key")
        result[key] = value
    return result


class ReplayAcquisition:
    def __init__(self, root: str | Path, filename: str = "replay.json"):
        if (not isinstance(filename, str) or not re.fullmatch(r"[A-Za-z0-9_-]+\.json", filename)
                or filename.lower() == "manifest.json"):
            raise ReplayError("invalid_replay_name")
        try:
            self._root = Path(root).resolve(strict=True)
        except OSError:
            raise ReplayError("replay_io_error") from None
        self._path = self._root / filename
        self._documents = ()
        self._config = None

    def discover(self, config: RunConfig, cancel: Cancellation) -> DiscoveryBatch:
        self._documents = ()
        self._config = None
        cancel.raise_if_cancelled()
        if config.acquisition_mode is not AcquisitionMode.REPLAY:
            raise ReplayError("replay_mode_required")
        limit = min(config.max_bytes, MAX_FILE_BYTES)
        try:
            before = self._path.lstat()
            if self._path.is_symlink() or not stat.S_ISREG(before.st_mode):
                raise ReplayError("unsafe_replay_file")
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(self._path, flags)
            with os.fdopen(fd, "rb") as stream:
                opened = os.fstat(stream.fileno())
                if (not stat.S_ISREG(opened.st_mode) or
                        (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino)):
                    raise ReplayError("unsafe_replay_file")
                chunks, size = [], 0
                while size <= limit:
                    cancel.raise_if_cancelled()
                    chunk = stream.read(min(65536, limit + 1 - size))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    size += len(chunk)
                if size > limit:
                    raise ReplayError("file_byte_limit")
        except OSError:
            raise ReplayError("replay_io_error") from None
        cancel.raise_if_cancelled()
        try:
            raw = b"".join(chunks).decode("utf-8", errors="strict")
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
            def invalid_constant(value):
                raise ReplayError("invalid_json")
            payload = json.loads(raw, object_pairs_hook=_object, parse_constant=invalid_constant)
        except (UnicodeError, ValueError, RecursionError) as exc:
            code = exc.code if isinstance(exc, ReplayError) else "invalid_json"
            raise ReplayError(code) from None
        if (not isinstance(payload, dict) or set(payload) != {"schema_version", "records"}
                or type(payload["schema_version"]) is not int or payload["schema_version"] != 1
                or not isinstance(payload["records"], list)):
            raise ReplayError("invalid_replay_schema")
        records = payload["records"]
        count = min(config.max_items, MAX_CANDIDATES)
        documents, issues = [], []
        for index, record in enumerate(records[:count]):
            cancel.raise_if_cancelled()
            try:
                document = self._record(record, config, cancel)
                if any(d.candidate.source_id == document.candidate.source_id and
                       d.candidate.source_version == document.candidate.source_version for d in documents):
                    raise ReplayError("duplicate_source")
                documents.append(document)
            except (ValueError, TypeError, UnicodeError) as exc:
                code = exc.code if isinstance(exc, ReplayError) else "invalid_record"
                issues.append(RecordIssue(code, index))
        cancel.raise_if_cancelled()
        self._documents = tuple(documents)
        self._config = config
        return DiscoveryBatch("replay", "v1", tuple(d.candidate for d in documents),
                              tuple(issues), len(records) > count)

    def _record(self, record, config, cancel):
        if not isinstance(record, dict) or set(record) - {"candidate", "segments", "availability"}:
            raise ReplayError("invalid_record")
        values = record.get("candidate")
        allowed = {"source_id", "title", "doi", "authors", "published_date", "abstract",
                   "urls", "source_version", "source_url", "pdf_url"}
        if not isinstance(values, dict) or set(values) - allowed:
            raise ReplayError("invalid_record")
        values = dict(values)
        for name, limit in (("source_id", 300), ("title", 1000)):
            _text(values.get(name), limit)
        for name, limit in (("doi", 300), ("published_date", 64), ("source_version", 200),
                            ("abstract", min(config.max_text_chars, MAX_TEXT_CHARS))):
            if name in values:
                if values[name] is not None:
                    _text(values[name], limit)
                elif name == "source_version":
                    raise ReplayError("invalid_record")
        for name in ("authors", "urls"):
            collection = values.get(name, [])
            if not isinstance(collection, list) or len(collection) > 64:
                raise ReplayError("candidate_collection_limit")
            for value in collection:
                cancel.raise_if_cancelled()
                _text(value, 300 if name == "authors" else 2000)
                if name == "urls":
                    _url(value)
        for name in ("source_url", "pdf_url"):
            if values.get(name) is not None:
                _url(values[name])
        entries = record.get("segments")
        if "segments" not in record:
            entries = ([{"locator": "abstract", "text": values["abstract"]}]
                       if values.get("abstract") else [])
        if not isinstance(entries, list) or len(entries) > min(config.max_pages, MAX_SEGMENTS):
            raise ReplayError("segment_limit")
        segments, total = [], 0
        for entry in entries:
            cancel.raise_if_cancelled()
            if not isinstance(entry, dict) or set(entry) != {"locator", "text"}:
                raise ReplayError("invalid_segment")
            locator = _text(entry["locator"], 64)
            if not re.fullmatch(r"[a-z0-9_]{1,64}", locator) or any(s.locator == locator for s in segments):
                raise ReplayError("invalid_locator")
            text = _text(entry["text"], min(config.max_text_chars, MAX_TEXT_CHARS))
            total += len(text)
            if total > min(config.max_text_chars, MAX_TEXT_CHARS):
                raise ReplayError("text_limit")
            text.encode("utf-8")
            segments.append(CanonicalSegment(locator, text))
        availability = Availability(record.get("availability", "abstract_only" if segments else "unavailable"))
        if (availability is Availability.UNAVAILABLE) != (not segments):
            raise ReplayError("availability_mismatch")
        values["provenance_digest"] = "sha256:" + hashlib.sha256(
            json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        candidate = Candidate(**values)
        return Document(candidate, availability, document_digest(segments), tuple(segments))

    def fetch(self, candidate: Candidate, config: RunConfig, cancel: Cancellation) -> Document:
        cancel.raise_if_cancelled()
        if config != self._config:
            raise ReplayError("replay_config_mismatch")
        for document in self._documents:
            if document.candidate == candidate:
                return document
        raise ReplayError("unknown_candidate")
