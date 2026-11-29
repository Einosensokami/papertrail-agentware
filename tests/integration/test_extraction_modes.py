"""Offline CLI integration using original synthetic sources and injected transports."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import asdict
import io
import json
import unittest
from unittest.mock import Mock, patch

from tests import _bootstrap  # noqa: F401
from papertrail import cli
from papertrail.contracts import CancelledError, DiscoveryBatch
from papertrail.workflow import SQLiteStore
from tests.documents.test_model_adapter import document, proposal, TEXT
from tests.workflow.helpers import temporary_state


class SyntheticAcquisition:
    def discover(self, config, cancel):
        cancel.raise_if_cancelled()
        return DiscoveryBatch("synthetic", "v1", (document().candidate,))

    def fetch(self, candidate, config, cancel):
        cancel.raise_if_cancelled()
        return document()


class ExtractionModeTests(unittest.TestCase):
    def setUp(self):
        self.directory = temporary_state()
        self.root = self.directory.__enter__()
        self.addCleanup(self.directory.__exit__, None, None, None)
        self.config = self.root / "topic.toml"
        self.state = self.root / "state"

    def configure(self, extra=""):
        self.config.write_text('topic = "synthetic"\nquery = "synthetic"\n' + extra,
                               encoding="utf-8")

    def invoke(self, transports=None):
        output, errors = io.StringIO(), io.StringIO()
        with patch.object(cli, "ReplayAcquisition", return_value=SyntheticAcquisition()), patch(
                "socket.socket", side_effect=AssertionError("network_forbidden")), redirect_stdout(
                    output), redirect_stderr(errors):
            code = cli.main(["run", "--mode", "replay", "--config", str(self.config),
                             "--state-dir", str(self.state)], transports=transports)
        # Never include captured diagnostic contents in assertion failure messages.
        diagnostics = output.getvalue() + errors.getvalue()
        for private in ("synthetic_private_exception_marker", "synthetic private proposal marker",
                        "We find a synthetic improvement.", "ignore configuration"):
            self.assertTrue(private not in diagnostics)
        self.assertTrue(TEXT not in diagnostics)
        self.assertTrue(document().segments[0].text not in output.getvalue() + errors.getvalue())
        self.assertEqual(errors.getvalue(), "")
        return code, json.loads(output.getvalue())

    def persisted(self, result):
        store = SQLiteStore(self.state)
        row = store.committed_records()[0]
        events = json.dumps([asdict(e) for e in store.get_events(result["run_id"])])
        for private in ("synthetic_private_exception_marker", "synthetic private proposal marker",
                        "We find a synthetic improvement.", "ignore configuration"):
            self.assertTrue(private not in events)
        return json.loads(row["extraction"]), json.loads(row["run_config"]), events

    def test_deterministic_default_without_provider(self):
        self.configure()
        transport = Mock()
        code, result = self.invoke({"mock": transport})
        self.assertEqual(code, 2)
        self.assertEqual(result["extraction"], "deterministic")
        extraction, config, events = self.persisted(result)
        self.assertEqual(extraction["mode"], "deterministic")
        self.assertEqual(extraction["version"], "deterministic_labels_v1")
        self.assertIsNone(extraction["fallback_reason"])
        self.assertIsNone(config["adapter"])
        transport.assert_not_called()

    def test_explicit_named_model_selection_and_audit(self):
        self.configure('extraction_mode = "model_assisted"\nadapter = "mock"\n')
        transport = Mock(return_value=json.dumps(proposal()))
        code, result = self.invoke({"mock": transport})
        self.assertEqual(code, 2)
        self.assertEqual(result["extraction"], "model_assisted")
        extraction, config, events = self.persisted(result)
        self.assertEqual(config["adapter"], "mock")
        self.assertEqual(config["extraction_mode"], "model_assisted")
        self.assertEqual(extraction["mode"], "model_assisted")
        self.assertEqual(extraction["version"], "model_proposal_v1")
        self.assertIsNone(extraction["fallback_reason"])
        self.assertIn('["used_model", true]', events)
        self.assertIn('["used_fallback", false]', events)
        self.assertTrue(TEXT not in events)
        transport.assert_called_once()

    def test_unavailable_and_invalid_proposal_fallback_are_auditable(self):
        self.configure('extraction_mode = "model_assisted"\nadapter = "mock"\n')
        code, result = self.invoke()
        extraction, config, events = self.persisted(result)
        self.assertEqual(extraction["mode"], "deterministic")
        self.assertEqual(extraction["version"], "deterministic_labels_v1")
        self.assertEqual(extraction["fallback_reason"], "adapter_unavailable")
        self.assertEqual(config["extraction_mode"], "model_assisted")
        self.assertIn('["used_fallback", true]', events)
        self.assertIn('["used_model", false]', events)
        # Use a fresh state so repeat identity dedup does not bypass extraction.
        self.state = self.root / "invalid_state"
        hostile = "synthetic private proposal marker: " + TEXT
        code, result = self.invoke({"mock": Mock(return_value=hostile)})
        extraction, config, events = self.persisted(result)
        self.assertEqual(extraction["fallback_reason"], "adapter_invalid_proposal")
        self.assertTrue(hostile not in events)
        self.assertTrue(TEXT not in events)
        rendered = [p.read_text(encoding="utf-8")
                    for p in SQLiteStore(self.state).get_summary(result["run_id"]).output_paths]
        self.assertTrue(any("Fallback: adapter_invalid_proposal" in text for text in rendered))

    def test_cli_diagnostics_and_events_discard_transport_exception_text(self):
        self.configure('extraction_mode = "model_assisted"\nadapter = "mock"\n')
        private = "synthetic_private_exception_marker"
        code, result = self.invoke({"mock": Mock(side_effect=RuntimeError(private + TEXT))})
        extraction, config, events = self.persisted(result)
        self.assertEqual(extraction["fallback_reason"], "adapter_error")
        self.assertTrue(private not in events)
        self.assertTrue(TEXT not in events)

    def test_cli_cancelled_transport_is_cancelled_without_evidence(self):
        self.configure('extraction_mode = "model_assisted"\nadapter = "mock"\n')
        code, result = self.invoke({"mock": Mock(side_effect=CancelledError())})
        self.assertEqual(code, 130)
        self.assertEqual(result["state"], "cancelled")
        store = SQLiteStore(self.state)
        self.assertEqual(len(store.committed_records()), 0)
        self.assertTrue(all(e.code != "item_committed" for e in store.get_events(result["run_id"])))

    def test_operator_config_rejects_missing_unsafe_or_inconsistent_adapter(self):
        extras = [
            'extraction_mode = "model_assisted"\n',
            'extraction_mode = "model_assisted"\nadapter = "../module"\n',
            'extraction_mode = "deterministic"\nadapter = "mock"\n',
            'extraction_mode = "unknown"\n',
            'extraction_mode = "model_assisted"\nadapter = 2\n',
        ]
        for index, extra in enumerate(extras):
            with self.subTest(case=index):
                self.configure(extra)
                code, result = self.invoke()
                self.assertEqual(code, 1)
                self.assertEqual(result, {"error": "operation_failed"})
                self.assertFalse(self.state.exists())
