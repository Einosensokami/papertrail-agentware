"""Synchronous workflow orchestration over schema-v1 records.

Ports use the signatures in IMPLEMENTATION_PLAN.md. Acquisition and extraction
must poll the token or own a bounded worker that does so. The runner cannot
forcibly stop arbitrary code or enforce resource limits inside port implementations.
"""

from time import monotonic

from papertrail.contracts import (
    Availability, CancelToken, CancelledError, Document, EvidenceState, IdentityState,
    ItemOutcome, ItemState, RunState,
)
from .control import DeadlineExceeded, PersistentCancelToken
from .render import render_run
from .store import FIELDS


def _process(candidate, record_id, config, acquisition, extractor, validator, decision, cancel):
    cancel.raise_if_cancelled()
    if decision.state is IdentityState.DUPLICATE:
        return ItemOutcome(record_id, ItemState.DUPLICATE, "duplicate", decision), Document(candidate, Availability.UNAVAILABLE), None
    if decision.state in (IdentityState.AMBIGUOUS, IdentityState.CONFLICT):
        return ItemOutcome(record_id, ItemState.NEEDS_REVIEW, "identity_review", decision), Document(candidate, Availability.UNAVAILABLE), None
    cancel.raise_if_cancelled()
    document = acquisition.fetch(candidate, config, cancel)
    if document.candidate != candidate:
        raise ValueError("acquisition candidate mismatch")
    cancel.raise_if_cancelled()
    if document.availability is Availability.UNAVAILABLE:
        return ItemOutcome(record_id, ItemState.PARTIAL, "document_unavailable", decision), document, None
    extraction = extractor.extract(document, cancel)
    cancel.raise_if_cancelled()
    issues = validator.validate(document, extraction)
    cancel.raise_if_cancelled()
    if issues:
        return ItemOutcome(record_id, ItemState.NEEDS_REVIEW, "invalid_evidence", decision), document, None
    partial = (document.availability is not Availability.FULLTEXT or
               any(getattr(extraction, name).state is not EvidenceState.SUPPORTED for name in FIELDS))
    state = ItemState.PARTIAL if partial else (
        ItemState.UPDATED if decision.state is IdentityState.REVISION else ItemState.ADDED)
    return ItemOutcome(record_id, state, "partial_coverage" if partial else "validated", decision), document, extraction


def run_once(config, acquisition, extractor, validator, store, cancel=None):
    """Return the persisted summary. Run IDs are exposed by active_run_id().

    Discovered/rejected records get position-based IDs. Unexpected exceptions map
    to fixed codes; exception text and adapter-supplied issue text are discarded.
    """
    run_id = store.start_run(config)
    token = PersistentCancelToken(store, run_id, cancel or CancelToken(),
                                  monotonic() + config.deadline_seconds)
    expected = []
    state = RunState.SUCCEEDED
    issues = []
    truncated = False
    phase = "discovery"
    try:
        token.raise_if_cancelled()
        batch = acquisition.discover(config, token)
        # Establish all outcomes even if discovery returned just as stop arrived.
        rejected = sorted({issue.record_index for issue in batch.issues if issue.record_index is not None})
        expected = [f"item_{index}" for index in range(len(batch.candidates))]
        expected += [f"rejected_{index}" for index in rejected]
        truncated = batch.truncated or len(batch.candidates) > config.max_items
        if batch.issues:
            issues.append("discovery_issues")
        token.raise_if_cancelled()
        phase = "items"
        for index in rejected:
            token.raise_if_cancelled()
            store.record_item(run_id, ItemOutcome(f"rejected_{index}", ItemState.FAILED, "record_rejected"), cancel=token)
        for index, candidate in enumerate(batch.candidates):
            token.raise_if_cancelled()
            record_id = f"item_{index}"
            if index >= config.max_items:
                outcome, document, extraction = (
                    ItemOutcome(record_id, ItemState.NEEDS_REVIEW, "item_limit"), None, None)
            else:
                decision = store.resolve(candidate)
                try:
                    outcome, document, extraction = _process(
                        candidate, record_id, config, acquisition, extractor, validator, decision, token)
                except (CancelledError, DeadlineExceeded):
                    raise
                except Exception:
                    outcome, document, extraction = (
                        ItemOutcome(record_id, ItemState.FAILED, "item_error"), None, None)
            # Store failure is a run failure, not a per-item processing error.
            token.raise_if_cancelled()
            store.record_item(run_id, outcome, document, extraction, cancel=token)
        token.raise_if_cancelled()
    except CancelledError:
        state = RunState.CANCELLED
    except DeadlineExceeded:
        state = RunState.PARTIAL
        truncated = True
        issues.append("deadline_exceeded")
    except Exception:
        state = RunState.FAILED
        issues.append("discovery_failed" if phase == "discovery" else "store_failed")

    # Cancellation/failure bookkeeping adds outcomes only, never paper evidence.
    committed = {outcome.record_id for outcome in store.get_outcomes(run_id)}
    pending = [ItemOutcome(record_id,
                           ItemState.CANCELLED if state is RunState.CANCELLED else ItemState.FAILED,
                           "cancelled" if state is RunState.CANCELLED else "run_interrupted")
               for record_id in expected if record_id not in committed]
    store.record_pending(run_id, pending)
    paths = ()
    try:
        paths = render_run(store, run_id)
    except Exception:
        issues.append("render_failed")
        if state is RunState.SUCCEEDED:
            state = RunState.PARTIAL
    try:
        token.raise_if_cancelled()
    except CancelledError:
        state = RunState.CANCELLED
    except DeadlineExceeded:
        truncated = True
        issues.append("deadline_exceeded")
        if state is RunState.SUCCEEDED:
            state = RunState.PARTIAL
    return store.finish_run(run_id, state, issues=issues, truncated=truncated, output_paths=paths)
