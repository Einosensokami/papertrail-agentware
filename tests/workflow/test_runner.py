from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

from tests import _bootstrap  # noqa: F401
from papertrail.contracts import (
    Availability, CancelToken, EvidenceState, FieldEvidence, RecordIssue,
    RunConfig, RunState, ValidationIssue,
)
from papertrail.workflow import SQLiteStore, run_once
from tests.workflow.helpers import (
    Acquisition, Extractor, Validator, candidate, document, temporary_state,
)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.directory = temporary_state()
        self.root = self.directory.__enter__()
        self.addCleanup(self.directory.__exit__, None, None, None)
        self.store = SQLiteStore(self.root)
        self.config = RunConfig("topic", "query", state_root=self.root)
        self.paper = candidate(doi="10.1234/test")

    def run_workflow(self, acquisition=None, extractor=None, validator=None, cancel=None):
        return run_once(self.config, acquisition or Acquisition((self.paper,)),
                        extractor or Extractor(), validator or Validator(), self.store, cancel)

    def test_complete_repeat_and_render_only_committed_state(self):
        summary = self.run_workflow()
        self.assertEqual(summary.state, RunState.SUCCEEDED)
        self.assertEqual(summary.counts, (("added", 1),))
        self.assertEqual(len(summary.output_paths), 2)
        reading, brief = [path.read_text(encoding="utf-8") for path in summary.output_paths]
        self.assertIn("research_question: supported", reading)
        self.assertIn("Locator: test_line_1", reading)
        self.assertIn("Acquisition: replay", brief)
        self.assertIn("item_0: added", brief)
        repeat = Acquisition((self.paper,))
        summary2 = self.run_workflow(repeat)
        self.assertEqual(summary2.state, RunState.SUCCEEDED)
        self.assertEqual(summary2.counts, (("duplicate", 1),))
        self.assertEqual(repeat.fetches, [])
        self.assertEqual(len(self.store.committed_records()), 1)

    def test_revision_retains_both_versions_and_conflict_does_not_overwrite(self):
        self.run_workflow()
        revised = replace(self.paper, source_id="arxiv:2611.00001v2", source_version="v2")
        summary = self.run_workflow(Acquisition((revised,)))
        self.assertEqual(summary.counts, (("updated", 1),))
        self.assertEqual(len(self.store.committed_records()), 2)
        conflict = replace(revised, doi="10.1234/conflicting")
        summary = self.run_workflow(Acquisition((conflict,)))
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertEqual(summary.counts, (("needs_review", 1),))
        self.assertEqual(len(self.store.committed_records()), 2)

    def test_ambiguity_needs_review_without_fetch(self):
        self.run_workflow()
        ambiguous = replace(self.paper, source_id="different", doi=None)
        acquisition = Acquisition((ambiguous,))
        summary = self.run_workflow(acquisition)
        self.assertEqual(summary.counts, (("needs_review", 1),))
        self.assertEqual(acquisition.fetches, [])

    def test_partial_abstract_and_missing_fields(self):
        class AbstractAcquisition(Acquisition):
            def fetch(self, paper, config, cancel):
                return document(paper, Availability.ABSTRACT_ONLY)

        summary = self.run_workflow(AbstractAcquisition((self.paper,)))
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertEqual(summary.counts, (("partial", 1),))

    def test_missing_fields_make_fulltext_partial(self):
        class MissingExtractor(Extractor):
            def extract(self, doc, cancel):
                return replace(super().extract(doc, cancel), limitations=FieldEvidence())

        summary = self.run_workflow(extractor=MissingExtractor())
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertEqual(summary.counts, (("partial", 1),))

    def test_unavailable_document_is_partial_without_canonical_insert(self):
        class Unavailable(Acquisition):
            def fetch(self, paper, config, cancel):
                return document(paper, Availability.UNAVAILABLE)

        summary = self.run_workflow(Unavailable((self.paper,)))
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertEqual(summary.counts, (("partial", 1),))
        self.assertEqual(self.store.committed_records(), ())

    def test_mixed_failures_and_rejections_have_one_outcome_each(self):
        class Mixed(Acquisition):
            def fetch(self, paper, config, cancel):
                if paper.source_id == "broken":
                    raise ValueError("source_text_canary")
                return super().fetch(paper, config, cancel)

        batch = Mixed((self.paper, candidate("broken", "Unrelated synthetic failure")),
                      issues=(RecordIssue("source_text_canary", 7), RecordIssue("other_issue", 7)))
        summary = self.run_workflow(batch)
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertEqual(dict(summary.counts), {"added": 1, "failed": 2})
        self.assertEqual(len(self.store.get_outcomes(summary.run_id)), 3)
        safe = repr(self.store.get_events(summary.run_id)) + repr(summary)
        self.assertNotIn("source_text_canary", safe)
        self.assertNotIn("other_issue", safe)

    def test_invalid_evidence_needs_review_without_insert(self):
        class Reject(Validator):
            def validate(self, doc, result):
                return [ValidationIssue("source_text_canary")]

        summary = self.run_workflow(validator=Reject())
        self.assertEqual(summary.counts, (("needs_review", 1),))
        self.assertEqual(self.store.committed_records(), ())
        self.assertNotIn("source_text_canary", repr(summary))

    def test_empty_and_truncated_runs(self):
        summary = self.run_workflow(Acquisition())
        self.assertEqual(summary.state, RunState.SUCCEEDED)
        summary = self.run_workflow(Acquisition(truncated=True))
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertTrue(summary.truncated)

    def test_item_limit_checks_before_fetch(self):
        self.config = replace(self.config, max_items=1)
        acq = Acquisition((self.paper, candidate("second", "Another synthetic work")))
        summary = self.run_workflow(acq)
        self.assertTrue(summary.truncated)
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertEqual(len(acq.fetches), 1)
        self.assertEqual(dict(summary.counts), {"added": 1, "needs_review": 1})

    def test_cancellation_before_discovery_and_commit(self):
        token = CancelToken(True)
        acquisition = Acquisition((self.paper,))
        with patch.object(acquisition, "discover", wraps=acquisition.discover) as discover:
            summary = self.run_workflow(acquisition, cancel=token)
        discover.assert_not_called()
        self.assertEqual(summary.state, RunState.CANCELLED)
        self.assertEqual(self.store.committed_records(), ())

        token = CancelToken()

        class CancelValidator(Validator):
            def validate(self, doc, result):
                token.cancel()
                return []

        summary = self.run_workflow(validator=CancelValidator(), cancel=token)
        self.assertEqual(summary.state, RunState.CANCELLED)
        self.assertEqual(summary.counts, (("cancelled", 1),))
        self.assertEqual(self.store.committed_records(), ())

    def test_persisted_stop_prevents_next_item_and_retains_first(self):
        second = candidate("second", "Unrelated second study")
        store = self.store

        class StopSecond(Acquisition):
            def fetch(self, paper, config, cancel):
                if paper == second:
                    SQLiteStore(config.state_root).request_stop(store.active_run_id())
                    cancel.raise_if_cancelled()
                return super().fetch(paper, config, cancel)

        summary = self.run_workflow(StopSecond((self.paper, second)))
        self.assertEqual(summary.state, RunState.CANCELLED)
        self.assertEqual(dict(summary.counts), {"added": 1, "cancelled": 1})
        self.assertEqual(len(self.store.committed_records()), 1)
        brief = summary.output_paths[1].read_text(encoding="utf-8")
        self.assertIn("cancelled: 1", brief)

    def test_discovery_store_render_failures_are_sanitized(self):
        acquisition = Acquisition()
        with patch.object(acquisition, "discover", side_effect=ValueError("source_text_canary")):
            summary = self.run_workflow(acquisition)
        self.assertEqual(summary.state, RunState.FAILED)
        self.assertEqual(summary.issues[0].code, "discovery_failed")

        with patch.object(self.store, "record_item", side_effect=sqlite3.OperationalError("source_text_canary")):
            summary = self.run_workflow()
        self.assertEqual(summary.state, RunState.FAILED)
        self.assertEqual(summary.issues[0].code, "store_failed")

        with patch("papertrail.workflow.runner.render_run", side_effect=OSError("source_text_canary")):
            summary = self.run_workflow()
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertEqual(summary.issues[0].code, "render_failed")
        self.assertEqual(summary.output_paths, ())
        self.assertEqual(len(self.store.committed_records()), 1)

    def test_deadline_exhaustion_is_partial(self):
        from papertrail.workflow.control import DeadlineExceeded
        acquisition = Acquisition()
        with patch.object(acquisition, "discover", side_effect=DeadlineExceeded()):
            summary = self.run_workflow(acquisition)
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertTrue(summary.truncated)

    def test_renderer_rejects_link_before_writing(self):
        link = self.root / "reading-list.md"
        target = self.root / "target.md"
        target.write_text("retained", encoding="utf-8")
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("host does not permit symlink creation")
        summary = self.run_workflow()
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertEqual(summary.issues[0].code, "render_failed")
        self.assertEqual(target.read_text(encoding="utf-8"), "retained")

    def test_deadline_in_rendering_cannot_finish_successfully(self):
        from papertrail.workflow.render import render_run
        clock = [0]

        def slow_render(store, run_id):
            paths = render_run(store, run_id)
            clock[0] = 20
            return paths

        with patch("papertrail.workflow.runner.monotonic", lambda: clock[0]), \
             patch("papertrail.workflow.control.monotonic", lambda: clock[0]), \
             patch("papertrail.workflow.runner.render_run", slow_render):
            summary = self.run_workflow()
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertTrue(summary.truncated)
        self.assertEqual(summary.issues[0].code, "deadline_exceeded")

    def test_identity_store_failure_ends_run(self):
        with patch.object(self.store, "resolve", side_effect=sqlite3.OperationalError("source_text_canary")):
            summary = self.run_workflow()
        self.assertEqual(summary.state, RunState.FAILED)
        self.assertEqual(summary.issues[0].code, "store_failed")
