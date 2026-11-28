"""Exact citation integrity checks, not scientific or semantic verification."""

import hashlib
import json

from papertrail.contracts import (
    Availability, CanonicalSegment, Document, EvidenceState, PaperExtraction, ValidationIssue,
)

FIELDS = ("research_question", "method", "data", "results", "limitations")
MAX_TEXT_CHARS = 200_000
MAX_SEGMENTS = 64


def document_digest(segments: tuple[CanonicalSegment, ...]) -> str:
    """Hash ordered [locator, text] pairs as compact UTF-8 JSON (schema v1)."""
    payload = json.dumps([[s.locator, s.text] for s in segments],
                         ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


class EvidenceValidator:
    """Callers must reject extractions with any issues before storage."""

    def validate(self, document: Document, extraction: PaperExtraction) -> list[ValidationIssue]:
        issues = []
        if (len(document.segments) > MAX_SEGMENTS or
                sum(len(s.text) for s in document.segments) > MAX_TEXT_CHARS):
            return [ValidationIssue("document_limit")]
        segments = {s.locator: s.text for s in document.segments}
        if len(segments) != len(document.segments):
            issues.append(ValidationIssue("duplicate_locator"))
        try:
            digest = document_digest(document.segments)
        except UnicodeError:
            return [ValidationIssue("invalid_document_text")]
        if document.digest != digest:
            issues.append(ValidationIssue("document_digest_mismatch"))
        if document.availability is Availability.UNAVAILABLE and document.segments:
            issues.append(ValidationIssue("unavailable_has_segments"))
        for name in FIELDS:
            field = getattr(extraction, name)
            if len(field.spans) > 8:
                issues.append(ValidationIssue("span_limit", name))
                continue
            if field.state is EvidenceState.MISSING and field.spans:
                issues.append(ValidationIssue("missing_has_spans", name))
            for span in field.spans:
                def issue(code):
                    issues.append(ValidationIssue(code, name, span.locator))
                if span.document_digest != document.digest:
                    issue("span_digest_mismatch")
                if span.source_id != document.candidate.source_id:
                    issue("source_id_mismatch")
                if not document.candidate.source_url or span.source_url != document.candidate.source_url:
                    issue("source_url_mismatch")
                text = segments.get(span.locator)
                if text is None:
                    issue("unknown_locator")
                elif not 0 <= span.start < span.end <= len(text):
                    issue("span_bounds")
                elif text[span.start:span.end] != span.quote:
                    issue("quote_mismatch")
        return issues
