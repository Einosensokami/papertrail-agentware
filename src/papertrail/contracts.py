"""Immutable schema-v1 records shared by PaperTrail components."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from math import isfinite
from pathlib import Path
import re
from typing import Protocol


class AcquisitionMode(str, Enum):
    REPLAY = "replay"
    LIVE = "live"


class ExtractionMode(str, Enum):
    DETERMINISTIC = "deterministic"
    MODEL_ASSISTED = "model_assisted"


class Availability(str, Enum):
    FULLTEXT = "fulltext"
    ABSTRACT_ONLY = "abstract_only"
    UNAVAILABLE = "unavailable"


class IdentityState(str, Enum):
    NEW = "new"
    DUPLICATE = "duplicate"
    REVISION = "revision"
    AMBIGUOUS = "ambiguous"
    CONFLICT = "conflict"


class EvidenceState(str, Enum):
    SUPPORTED = "supported"
    MISSING = "missing"
    AMBIGUOUS = "ambiguous"
    CONFLICTING = "conflicting"


class ItemState(str, Enum):
    ADDED = "added"
    UPDATED = "updated"
    DUPLICATE = "duplicate"
    PARTIAL = "partial"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


def _enum(value: Enum, enum_type: type[Enum], name: str) -> Enum:
    try:
        return enum_type(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid {name}: {value!r}") from exc


def _nonempty(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 200_000:
        raise ValueError(f"{name} must be a non-empty string")
    return value


def _bounded(value: str, name: str, limit: int) -> str:
    _nonempty(value, name)
    if len(value) > limit:
        raise ValueError(f"{name} is too long")
    return value


_SAFE_CODE = re.compile(r"[a-z0-9_]{1,64}\Z", re.ASCII)


def _code(value: str, name: str = "code") -> str:
    if not isinstance(value, str) or not _SAFE_CODE.fullmatch(value):
        raise ValueError(f"{name} must match [a-z0-9_]{{1,64}}")
    return value


def _sequence(value: object, name: str) -> tuple:
    if isinstance(value, (str, bytes)) or not isinstance(value, (tuple, list)):
        raise TypeError(f"{name} must be a tuple or list, not text")
    return tuple(value)


def _pairs(value: object, name: str) -> tuple[tuple[object, object], ...]:
    pairs = _sequence(value, name)
    result = []
    for pair in pairs:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            raise TypeError(f"{name} members must be key/value pairs")
        result.append((pair[0], pair[1]))
    return tuple(result)


def _unique_codes(pairs: tuple[tuple[object, object], ...], name: str) -> None:
    keys = []
    for key, _ in pairs:
        _code(key, f"{name} key")
        keys.append(key)
    if len(set(keys)) != len(keys):
        raise ValueError(f"{name} keys must be unique")


def _timestamp(value: str, name: str) -> datetime:
    if not isinstance(value, str) or "T" not in value:
        raise ValueError(f"{name} must be a timezone-aware UTC ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a timezone-aware UTC ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ValueError(f"{name} must use UTC")
    return parsed


def _positive(value: int | float, name: str) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not isfinite(value)
        or value <= 0
    ):
        raise ValueError(f"{name} must be positive")


@dataclass(frozen=True, slots=True)
class RunConfig:
    topic: str
    query: str
    acquisition_mode: AcquisitionMode = AcquisitionMode.REPLAY
    extraction_mode: ExtractionMode = ExtractionMode.DETERMINISTIC
    adapter: str | None = None
    state_root: Path = Path("var/papertrail")
    max_items: int = 3
    max_bytes: int = 2_000_000
    max_pages: int = 20
    max_text_chars: int = 200_000
    timeout_seconds: float = 10.0
    deadline_seconds: float = 15.0

    def __post_init__(self) -> None:
        _nonempty(self.topic, "topic")
        _nonempty(self.query, "query")
        object.__setattr__(self, "acquisition_mode", _enum(self.acquisition_mode, AcquisitionMode, "acquisition_mode"))
        object.__setattr__(self, "extraction_mode", _enum(self.extraction_mode, ExtractionMode, "extraction_mode"))
        if self.adapter is not None:
            _nonempty(self.adapter, "adapter")
        object.__setattr__(self, "state_root", Path(self.state_root))
        for name in ("max_items", "max_bytes", "max_pages", "max_text_chars"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")
            _positive(value, name)
        for name in ("timeout_seconds", "deadline_seconds"):
            _positive(getattr(self, name), name)


@dataclass(frozen=True, slots=True)
class Candidate:
    source_id: str
    title: str
    doi: str | None = None
    authors: tuple[str, ...] = ()
    published_date: str | None = None
    abstract: str | None = None
    urls: tuple[str, ...] = ()
    provenance_digest: str | None = None
    source_version: str = "unknown"
    source_url: str | None = None
    pdf_url: str | None = None

    def __post_init__(self) -> None:
        _bounded(self.source_id, "source_id", 300)
        _bounded(self.title, "title", 1000)
        _bounded(self.source_version, "source_version", 200)
        for name in ("source_url", "pdf_url", "doi", "published_date", "abstract", "provenance_digest"):
            value = getattr(self, name)
            if value is not None:
                limit = {"source_url": 2000, "pdf_url": 2000, "doi": 300, "published_date": 64,
                         "abstract": 200_000, "provenance_digest": 200}[name]
                _bounded(value, name, limit)
        authors = _sequence(self.authors, "authors")
        urls = _sequence(self.urls, "urls")
        if len(authors) > 64 or len(urls) > 64:
            raise ValueError("candidate author and URL collections are limited to 64 entries")
        for author in authors:
            _nonempty(author, "author")
            if len(author) > 300:
                raise ValueError("author is too long")
        for url in urls:
            _bounded(url, "url", 2000)
        object.__setattr__(self, "authors", authors)
        object.__setattr__(self, "urls", urls)


@dataclass(frozen=True, slots=True)
class RecordIssue:
    code: str
    record_index: int | None = None

    def __post_init__(self) -> None:
        _code(self.code)
        if self.record_index is not None and (isinstance(self.record_index, bool) or not isinstance(self.record_index, int) or self.record_index < 0):
            raise ValueError("record_index must be a non-negative integer")


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: str
    field: str | None = None
    segment_locator: str | None = None

    def __post_init__(self) -> None:
        RecordIssue(self.code)
        for name in ("field", "segment_locator"):
            value = getattr(self, name)
            if value is not None:
                _code(value, name)


@dataclass(frozen=True, slots=True)
class DiscoveryBatch:
    source_id: str
    source_version: str
    candidates: tuple[Candidate, ...] = ()
    issues: tuple[RecordIssue, ...] = ()
    truncated: bool = False

    def __post_init__(self) -> None:
        _nonempty(self.source_id, "source_id")
        _nonempty(self.source_version, "source_version")
        candidates = _sequence(self.candidates, "candidates")
        issues = _sequence(self.issues, "issues")
        if any(not isinstance(item, Candidate) for item in candidates):
            raise TypeError("candidates must contain Candidate records")
        if any(not isinstance(item, RecordIssue) for item in issues):
            raise TypeError("issues must contain RecordIssue records")
        object.__setattr__(self, "candidates", candidates)
        object.__setattr__(self, "issues", issues)
        if not isinstance(self.truncated, bool):
            raise TypeError("truncated must be boolean")


@dataclass(frozen=True, slots=True)
class CanonicalSegment:
    locator: str
    text: str

    def __post_init__(self) -> None:
        _code(self.locator, "locator")
        _nonempty(self.text, "text")


@dataclass(frozen=True, slots=True)
class Document:
    candidate: Candidate
    availability: Availability
    digest: str = ""
    segments: tuple[CanonicalSegment, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "availability", _enum(self.availability, Availability, "availability"))
        segments = _sequence(self.segments, "segments")
        if not isinstance(self.candidate, Candidate) or any(not isinstance(item, CanonicalSegment) for item in segments):
            raise TypeError("document requires a Candidate and CanonicalSegment members")
        if not isinstance(self.digest, str) or len(self.digest) > 200:
            raise ValueError("digest must be a bounded string")
        object.__setattr__(self, "segments", segments)


@dataclass(frozen=True, slots=True)
class SourceSpan:
    document_digest: str
    source_id: str
    source_url: str
    locator: str
    start: int
    end: int
    quote: str

    def __post_init__(self) -> None:
        for name in ("document_digest", "source_id"):
            _nonempty(getattr(self, name), name)
        _bounded(self.source_url, "source_url", 2000)
        _code(self.locator, "locator")
        if (
            isinstance(self.start, bool)
            or isinstance(self.end, bool)
            or not isinstance(self.start, int)
            or not isinstance(self.end, int)
            or self.start < 0
            or self.end <= self.start
        ):
            raise ValueError("span offsets must be non-negative and end must exceed start")
        _nonempty(self.quote, "quote")
        if len(self.quote) != self.end - self.start:
            raise ValueError("quote length must match span offsets")


@dataclass(frozen=True, slots=True)
class FieldEvidence:
    state: EvidenceState = EvidenceState.MISSING
    spans: tuple[SourceSpan, ...] = ()
    reason: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", _enum(self.state, EvidenceState, "evidence state"))
        spans = _sequence(self.spans, "spans")
        if any(not isinstance(item, SourceSpan) for item in spans):
            raise TypeError("spans must contain SourceSpan records")
        object.__setattr__(self, "spans", spans)
        if self.reason is not None:
            _code(self.reason, "reason")
        if self.state is EvidenceState.SUPPORTED and not self.spans:
            raise ValueError("supported evidence requires at least one source span")


@dataclass(frozen=True, slots=True)
class PaperExtraction:
    research_question: FieldEvidence = field(default_factory=FieldEvidence)
    method: FieldEvidence = field(default_factory=FieldEvidence)
    data: FieldEvidence = field(default_factory=FieldEvidence)
    results: FieldEvidence = field(default_factory=FieldEvidence)
    limitations: FieldEvidence = field(default_factory=FieldEvidence)
    mode: ExtractionMode = ExtractionMode.DETERMINISTIC
    version: str = "v1"
    fallback_reason: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "mode", _enum(self.mode, ExtractionMode, "extraction mode"))
        _nonempty(self.version, "version")
        for name in ("research_question", "method", "data", "results", "limitations"):
            if not isinstance(getattr(self, name), FieldEvidence):
                raise TypeError(f"{name} must be FieldEvidence")
        if self.fallback_reason is not None:
            _code(self.fallback_reason, "fallback_reason")


@dataclass(frozen=True, slots=True)
class IdentityDecision:
    state: IdentityState
    keys: tuple[str, ...] = ()
    reason_code: str = "unspecified"

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", _enum(self.state, IdentityState, "identity state"))
        keys = _sequence(self.keys, "identity keys")
        for key in keys:
            if not isinstance(key, str):
                raise TypeError("identity keys must be strings")
            _nonempty(key, "identity key")
        object.__setattr__(self, "keys", keys)
        _code(self.reason_code, "reason_code")


@dataclass(frozen=True, slots=True)
class ItemOutcome:
    record_id: str
    state: ItemState
    reason_code: str = "unspecified"
    identity: IdentityDecision | None = None

    def __post_init__(self) -> None:
        _nonempty(self.record_id, "record_id")
        object.__setattr__(self, "state", _enum(self.state, ItemState, "item state"))
        _code(self.reason_code, "reason_code")
        if self.identity is not None and not isinstance(self.identity, IdentityDecision):
            raise TypeError("identity must be an IdentityDecision")


@dataclass(frozen=True, slots=True)
class RunSummary:
    run_id: str
    state: RunState
    acquisition_mode: AcquisitionMode
    extraction_mode: ExtractionMode
    started_at: str
    finished_at: str | None = None
    counts: tuple[tuple[str, int], ...] = ()
    issues: tuple[ValidationIssue, ...] = ()
    truncated: bool = False
    output_paths: tuple[Path, ...] = ()
    bounds: tuple[tuple[str, int | float], ...] = ()

    def __post_init__(self) -> None:
        _nonempty(self.run_id, "run_id")
        object.__setattr__(self, "state", _enum(self.state, RunState, "run state"))
        object.__setattr__(self, "acquisition_mode", _enum(self.acquisition_mode, AcquisitionMode, "acquisition_mode"))
        object.__setattr__(self, "extraction_mode", _enum(self.extraction_mode, ExtractionMode, "extraction_mode"))
        started = _timestamp(self.started_at, "started_at")
        if self.finished_at is not None:
            finished = _timestamp(self.finished_at, "finished_at")
            if finished < started:
                raise ValueError("finished_at precedes started_at")
        counts = _pairs(self.counts, "counts")
        bounds = _pairs(self.bounds, "bounds")
        if len(counts) > 32 or len(bounds) > 32:
            raise ValueError("counts and bounds may each contain at most 32 entries")
        _unique_codes(counts, "counts")
        _unique_codes(bounds, "bounds")
        for key, count in counts:
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise ValueError(f"count {key} must be a non-negative integer")
        for key, limit in bounds:
            if isinstance(limit, bool) or not isinstance(limit, (int, float)) or not isfinite(limit) or limit <= 0:
                raise ValueError(f"bound {key} must be a positive finite number")
        issues = _sequence(self.issues, "issues")
        paths = _sequence(self.output_paths, "output_paths")
        if any(not isinstance(item, ValidationIssue) for item in issues):
            raise TypeError("issues must contain ValidationIssue records")
        if any(not isinstance(item, (Path, str)) for item in paths):
            raise TypeError("output_paths must contain paths")
        object.__setattr__(self, "counts", counts)
        object.__setattr__(self, "bounds", bounds)
        object.__setattr__(self, "issues", issues)
        object.__setattr__(self, "output_paths", tuple(Path(path) for path in paths))
        if not isinstance(self.truncated, bool):
            raise TypeError("truncated must be boolean")


@dataclass(frozen=True, slots=True)
class AuditEvent:
    run_id: str
    sequence: int
    timestamp: str
    code: str
    metrics: tuple[tuple[str, int | float | bool], ...] = ()

    def __post_init__(self) -> None:
        _nonempty(self.run_id, "run_id")
        if isinstance(self.sequence, bool) or not isinstance(self.sequence, int) or self.sequence <= 0:
            raise ValueError("sequence must be a positive integer")
        _timestamp(self.timestamp, "timestamp")
        RecordIssue(self.code)
        metrics = _pairs(self.metrics, "metrics")
        if len(metrics) > 32:
            raise ValueError("metrics may contain at most 32 entries")
        _unique_codes(metrics, "metrics")
        for key, metric in metrics:
            if isinstance(metric, bool):
                continue
            if not isinstance(metric, (int, float)) or not isfinite(metric):
                raise ValueError(f"metric {key} must be a finite number or boolean")
        object.__setattr__(self, "metrics", metrics)


class Cancellation(Protocol):
    def is_cancelled(self) -> bool: ...

    def raise_if_cancelled(self) -> None: ...


@dataclass(slots=True)
class CancelToken:
    """Small local cancellation token suitable for synchronous workers."""

    _cancelled: bool = False

    def cancel(self) -> None:
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled

    def raise_if_cancelled(self) -> None:
        if self._cancelled:
            raise CancelledError("operation cancelled")


class CancelledError(Exception):
    """Raised when a local operation observes cancellation."""
