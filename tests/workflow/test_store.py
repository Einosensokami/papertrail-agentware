import json
import os
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

from tests import _bootstrap  # noqa: F401
from papertrail.contracts import AuditEvent, CancelToken, CancelledError, ItemOutcome, ItemState, RunConfig, RunState
from papertrail.workflow import PersistentCancelToken, SQLiteStore
from papertrail.workflow.store import ActiveRunError, IdentityChangedError
from tests.workflow.helpers import candidate, document, extraction, temporary_state


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = temporary_state()
        self.root = self.directory.__enter__()
        self.addCleanup(self.directory.__exit__, None, None, None)
        self.store = SQLiteStore(self.root)
        self.config = RunConfig("topic", "query", state_root=self.root)
        self.run_id = self.store.start_run(self.config)
        self.paper = candidate(doi="10.1234/test")
        self.doc = document(self.paper)

    def outcome(self, record_id="item_0"):
        return ItemOutcome(record_id, ItemState.ADDED, "validated", self.store.resolve(self.paper))

    def commit(self, record_id="item_0", cancel=None):
        self.store.record_item(self.run_id, self.outcome(record_id), self.doc,
                               extraction(self.doc), cancel=cancel)

    def test_persistence_and_atomic_item_event(self):
        self.commit()
        reopened = SQLiteStore(self.root)
        self.assertEqual(len(reopened.committed_records()), 1)
        self.assertEqual(reopened.get_summary(self.run_id).counts, (("added", 1),))
        self.assertEqual([e.code for e in reopened.get_events(self.run_id)],
                         ["run_started", "item_committed"])

    def test_one_active_run_and_unfinished_run_visible(self):
        with self.assertRaises(ActiveRunError):
            SQLiteStore(self.root).start_run(self.config)
        summary = self.store.get_summary(self.run_id)
        self.assertEqual(summary.state, RunState.RUNNING)
        self.assertIsNone(summary.finished_at)
        self.assertEqual(self.store.active_run_id(), self.run_id)

    def test_stop_is_idempotent_and_shared_across_connections(self):
        other = SQLiteStore(self.root)
        token = PersistentCancelToken(self.store, self.run_id)
        self.assertFalse(token.is_cancelled())
        self.assertTrue(other.request_stop(self.run_id))
        self.assertFalse(other.request_stop(self.run_id))
        self.assertTrue(token.is_cancelled())
        with self.assertRaises(CancelledError):
            self.commit(cancel=token)
        self.assertEqual(self.store.committed_records(), ())
        summary = self.store.finish_run(self.run_id, RunState.SUCCEEDED)
        self.assertEqual(summary.state, RunState.CANCELLED)
        self.assertFalse(other.request_stop(self.run_id))
        self.assertEqual([e.code for e in self.store.get_events(self.run_id)].count("stop_requested"), 1)

    def test_local_cancellation_after_writes_before_commit_rolls_back(self):
        class CancelAtCommit:
            def __init__(self):
                self.checks = 0

            def raise_if_cancelled(self):
                self.checks += 1
                if self.checks == 3:
                    raise CancelledError("operation cancelled")

        token = CancelAtCommit()
        with self.assertRaises(CancelledError):
            self.commit(cancel=token)
        self.assertEqual(token.checks, 3)
        self.assertEqual(self.store.committed_records(), ())
        self.assertEqual(self.store.get_outcomes(self.run_id), ())
        self.assertEqual(len(self.store.get_events(self.run_id)), 1)

    def test_event_failure_rolls_back_evidence_and_outcome(self):
        with patch.object(self.store, "_event", side_effect=sqlite3.OperationalError("synthetic")):
            with self.assertRaises(sqlite3.OperationalError):
                self.commit()
        self.assertEqual(self.store.committed_records(), ())
        self.assertEqual(self.store.get_outcomes(self.run_id), ())

    def test_stale_identity_cannot_commit(self):
        old_outcome = self.outcome()
        self.commit()
        with self.assertRaises(IdentityChangedError):
            self.store.record_item(self.run_id, old_outcome, self.doc, extraction(self.doc))
        self.assertEqual(len(self.store.committed_records()), 1)

    def test_unvalidated_excerpts_never_persist(self):
        from dataclasses import replace
        valid = extraction(self.doc)
        bad = replace(valid.method.spans[0], document_digest="incorrect")
        result = replace(valid, method=replace(valid.method, spans=(bad,)))
        with self.assertRaises(ValueError):
            self.store.record_item(self.run_id, self.outcome(), self.doc, result)
        self.assertEqual(self.store.committed_records(), ())

    def test_ordered_sanitized_events(self):
        event = AuditEvent(self.run_id, 2, "2026-11-28T00:00:00Z", "item_committed", (("items", 1),))
        self.store.append_event(event)
        with self.assertRaises(ValueError):
            self.store.append_event(event)
        for code, metrics in (("source_text_canary", ()), ("item_committed", (("source_text_canary", 1),)),
                              ("item_committed", (("items", 1.5),))):
            with self.assertRaises(ValueError):
                self.store.append_event(AuditEvent(self.run_id, 3, event.timestamp, code, metrics))
        self.assertEqual([e.sequence for e in self.store.get_events(self.run_id)], [1, 2])

    def test_partial_and_terminal_state_are_truthful(self):
        self.store.record_item(self.run_id, ItemOutcome("item_0", ItemState.FAILED, "item_error"))
        summary = self.store.finish_run(self.run_id, RunState.SUCCEEDED)
        self.assertEqual(summary.state, RunState.PARTIAL)
        with self.assertRaises(ValueError):
            self.store.finish_run(self.run_id, RunState.SUCCEEDED)
        with self.assertRaises(ValueError):
            self.commit()
        self.assertIsNone(self.store.active_run_id())

    def test_path_traversal_and_external_outputs_are_rejected(self):
        for path in ("../escape", self.root.parent):
            with self.assertRaises(ValueError):
                self.store.confined_path(path)
        with self.assertRaises(ValueError):
            self.store.brief_path("../escape")
        with self.assertRaises(ValueError):
            self.store.finish_run(self.run_id, RunState.SUCCEEDED, output_paths=(self.root.parent / "outside.md",))

    def test_symlink_escape_rejected_when_supported(self):
        outside = self.root / "outside"
        outside.mkdir()
        link = self.root / "linked"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("host does not permit symlink creation")
        with self.assertRaises(ValueError):
            self.store.confined_path("linked/output.md")
        with self.assertRaises(ValueError):
            SQLiteStore(link)

    def test_unknown_runs_and_untrusted_summary_issue_codes_rejected(self):
        with self.assertRaises(KeyError):
            self.store.request_stop("unknown")
        with self.assertRaises(ValueError):
            self.store.finish_run(self.run_id, RunState.PARTIAL, issues=("source_text_canary",))
