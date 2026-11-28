"""Diagnostic events deliberately accept no source-derived strings."""

from datetime import datetime, timezone

from papertrail.contracts import AuditEvent


EVENT_CODES = frozenset({
    "run_started", "item_committed", "item_interrupted", "stop_requested", "run_succeeded",
    "run_partial", "run_failed", "run_cancelled",
})
METRIC_KEYS = frozenset({"items", "added", "updated", "duplicate", "partial",
                         "needs_review", "failed", "cancelled", "used_model", "used_fallback"})


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def validate_event(event: AuditEvent) -> None:
    if event.code not in EVENT_CODES or any(key not in METRIC_KEYS for key, _ in event.metrics):
        raise ValueError("unsupported diagnostic event")
    if any(isinstance(value, float) or value < 0 or value > 1_000_000_000
           for _, value in event.metrics):
        raise ValueError("unsupported diagnostic metric")
