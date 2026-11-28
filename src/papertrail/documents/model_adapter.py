"""Offline proposal boundary with explicitly injected, trusted transports.

Transport(request_json, timeout_seconds) returns JSON str/bytes. No provider,
tools, filesystem or permission API is supplied. Transports must bound their
own work: timed-out daemon calls cannot be killed. This is not a Python sandbox.
Citation integrity does not establish semantic relevance or scientific truth.
"""
from dataclasses import replace
import json
import math
from queue import Empty, Queue
import re
from threading import Thread
from time import monotonic

from papertrail.contracts import (
    CancelledError, EvidenceState, ExtractionMode, FieldEvidence, PaperExtraction, SourceSpan,
)
from papertrail.documents.evidence import EvidenceValidator, FIELDS
from papertrail.documents.extract import DeterministicExtractor
from papertrail.workflow.control import DeadlineExceeded

MAX_PROPOSAL_BYTES = 65_536
VERSION = "model_proposal_v1"
_NAME = re.compile(r"[a-z][a-z0-9_]{0,31}\Z", re.ASCII)
_SPAN_KEYS = {"document_digest", "source_id", "source_url", "locator", "start", "end", "quote"}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("invalid_proposal")
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError("invalid_proposal")


def _proposal(raw):
    if type(raw) not in (str, bytes) or len(raw) > MAX_PROPOSAL_BYTES:
        raise ValueError("invalid_proposal")
    encoded = raw.encode("utf-8") if isinstance(raw, str) else raw
    if len(encoded) > MAX_PROPOSAL_BYTES:
        raise ValueError("invalid_proposal")
    value = json.loads(encoded.decode("utf-8"), object_pairs_hook=_object,
                       parse_constant=_reject_constant)
    if type(value) is not dict or set(value) != {"fields"}:
        raise ValueError("invalid_proposal")
    fields = value["fields"]
    if type(fields) is not dict or set(fields) != set(FIELDS):
        raise ValueError("invalid_proposal")
    evidence = {}
    for name in FIELDS:
        item = fields[name]
        # Only missing or one exact author-claim span; no generated claim prose.
        if type(item) is not dict or set(item) != {"state", "spans"}:
            raise ValueError("invalid_proposal")
        spans = item["spans"]
        if type(spans) is not list:
            raise ValueError("invalid_proposal")
        if item["state"] == "missing" and not spans:
            evidence[name] = FieldEvidence(reason="no_explicit_evidence")
        elif item["state"] == "supported" and len(spans) == 1:
            span = spans[0]
            if type(span) is not dict or set(span) != _SPAN_KEYS:
                raise ValueError("invalid_proposal")
            if any(type(span[k]) is not str for k in _SPAN_KEYS - {"start", "end"}):
                raise ValueError("invalid_proposal")
            if (type(span["start"]) is not int or type(span["end"]) is not int or
                    len(span["quote"]) > 4000):
                raise ValueError("invalid_proposal")
            evidence[name] = FieldEvidence(EvidenceState.SUPPORTED,
                                           (SourceSpan(**span),), "author_claim")
        else:
            raise ValueError("invalid_proposal")
    return PaperExtraction(**evidence, mode=ExtractionMode.MODEL_ASSISTED, version=VERSION)


class ModelAssistedExtractor:
    def __init__(self, adapter, transport=None, timeout_seconds=10.0):
        if not isinstance(adapter, str) or not _NAME.fullmatch(adapter):
            raise ValueError("invalid_adapter")
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
            raise ValueError("invalid_timeout")
        if transport is not None and not callable(transport):
            raise ValueError("invalid_transport")
        self.adapter = adapter
        self.transport = transport
        self.timeout_seconds = timeout_seconds

    def _call(self, request, cancel):
        results = Queue(maxsize=1)

        def invoke():
            try:
                results.put((True, self.transport(request, self.timeout_seconds)))
            except BaseException as exc:
                results.put((False, exc))

        end = monotonic() + self.timeout_seconds
        Thread(target=invoke, daemon=True).start()
        while True:
            cancel.raise_if_cancelled()
            remaining = end - monotonic()
            if remaining <= 0:
                raise TimeoutError()
            try:
                success, value = results.get(timeout=min(0.02, remaining))
            except Empty:
                continue
            cancel.raise_if_cancelled()
            if not success:
                raise value
            return value

    def extract(self, document, cancel):
        cancel.raise_if_cancelled()
        validator = EvidenceValidator()
        # Validate bounded canonical input before it can reach a transport.
        if validator.validate(document, PaperExtraction()):
            raise ValueError("invalid_document")
        reason = "adapter_unavailable"
        if self.transport is not None:
            request = json.dumps({"document_digest": document.digest,
                                  "source_id": document.candidate.source_id,
                                  "source_url": document.candidate.source_url,
                                  "segments": [{"locator": s.locator, "text": s.text}
                                               for s in document.segments]}, ensure_ascii=True)
            try:
                raw = self._call(request, cancel)
                cancel.raise_if_cancelled()
                reason = "adapter_invalid_proposal"
                result = _proposal(raw)
                cancel.raise_if_cancelled()
                if not validator.validate(document, result):
                    cancel.raise_if_cancelled()
                    return result
            except (CancelledError, DeadlineExceeded, KeyboardInterrupt, SystemExit):
                raise
            except TimeoutError:
                reason = "adapter_timeout"
            except Exception:
                # Never expose exception, proposal, or source-derived messages.
                if reason != "adapter_invalid_proposal":
                    reason = "adapter_error"
        cancel.raise_if_cancelled()
        result = DeterministicExtractor().extract(document, cancel)
        if validator.validate(document, result):
            raise ValueError("invalid_fallback_evidence")
        cancel.raise_if_cancelled()
        return replace(result, fallback_reason=reason)


def select_extractor(config, transports=None):
    """Names select operator-supplied mapping entries, never imports or paths."""
    if config.extraction_mode is ExtractionMode.DETERMINISTIC:
        if config.adapter is not None:
            raise ValueError("unexpected_adapter")
        return DeterministicExtractor()
    return ModelAssistedExtractor(config.adapter, (transports or {}).get(config.adapter),
                                  config.timeout_seconds)
