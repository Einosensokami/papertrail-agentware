"""End-to-end offline replay with a licensed excerpt and synthetic failures."""

from contextlib import redirect_stdout
from io import StringIO
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

from tests import _bootstrap
from papertrail import cli
from papertrail.contracts import RunConfig, RunState
from papertrail.documents.evidence import FIELDS
from papertrail.documents.replay import ReplayAcquisition
from papertrail.contracts import CancelToken
from papertrail.workflow import SQLiteStore

ROOT = Path(__file__).resolve().parents[2]


class CLIIntegrationTests(unittest.TestCase):
    def setUp(self):
        # mkdir avoids this Windows sandbox's restrictive tempfile directory ACLs.
        self.root = Path(__file__).resolve().parent / ("state_" + uuid4().hex)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        self.state = self.root / "state"

    def command(self, *args, expected=0):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"),
                   PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run(
            [sys.executable, "-m", "papertrail", *map(str, args)],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertNotIn("We ask whether", result.stdout)
        self.assertNotIn("Invented Researcher", result.stdout)
        self.assertNotIn("Original synthetic content", result.stdout)
        fixture = json.loads((ROOT / "fixtures/demo/replay.json").read_text(encoding="utf-8"))
        for record in fixture["records"]:
            for segment in record.get("segments", []):
                for line in segment["text"].splitlines():
                    self.assertNotIn(line, result.stdout)
            abstract = record["candidate"].get("abstract")
            if abstract:
                self.assertNotIn(abstract, result.stdout)
        return json.loads(result.stdout)

    def replay(self, config=None, expected=2):
        return self.command("run", "--mode", "replay", "--config",
                            config or ROOT / "config/topic.toml",
                            "--state-dir", self.state, expected=expected)

    def config(self, text):
        path = self.root / "topic.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_mixed_replay_citations_outputs_repeat_and_terminal_status(self):
        result = self.replay()
        self.assertEqual(result["state"], "partial")
        self.assertEqual(result["mode"], "replay")
        self.assertFalse(result["incomplete"])
        self.assertEqual(result["counts"], {"partial": 2, "needs_review": 1, "failed": 1})
        store = SQLiteStore(self.state)
        summary = store.get_summary(result["run_id"])
        self.assertEqual(summary.state, RunState.PARTIAL)
        self.assertIsNotNone(summary.finished_at)
        outcomes = {o.record_id: o for o in store.get_outcomes(summary.run_id)}
        self.assertEqual(outcomes["rejected_3"].reason_code, "record_rejected")
        self.assertEqual(outcomes["item_1"].state.value, "needs_review")
        self.assertEqual(outcomes["item_1"].identity.state.value, "ambiguous")
        self.assertEqual(outcomes["item_1"].identity.reason_code, "title_suggestion")
        self.assertEqual(outcomes["item_2"].reason_code, "document_unavailable")
        records = store.committed_records()
        self.assertEqual(len(records), 1)
        document = json.loads(records[0]["document"])
        candidate = json.loads(records[0]["candidate"])
        extraction = json.loads(records[0]["extraction"])
        text = document["segments"][0]["text"]
        reading = (self.state / "reading-list.md").read_text(encoding="utf-8")
        visible_reading = html.unescape(reading)
        self.assertEqual(document["availability"], "abstract_only")
        supported_fields = {"research_question", "method"}
        for field in FIELDS:
            if field not in supported_fields:
                self.assertEqual(extraction[field]["state"], "missing")
                self.assertEqual(extraction[field]["spans"], [])
                continue
            self.assertEqual(extraction[field]["state"], "supported")
            span = extraction[field]["spans"][0]
            self.assertTrue(text[span["start"]:span["end"]] == span["quote"],
                            "validated citation differs from its canonical source span")
            self.assertTrue(span["quote"] in visible_reading,
                            "validated citation is missing from the rendered reading list")
            self.assertEqual(span["document_digest"], document["digest"])
            self.assertEqual(span["source_id"], "acl:2024.findings-emnlp.449")
            self.assertEqual(span["source_url"], "https://aclanthology.org/2024.findings-emnlp.449/")
        self.assertEqual(candidate["doi"], "10.18653/v1/2024.findings-emnlp.449")
        provenance = (ROOT / "docs/replay-fixture-provenance.md").read_text(encoding="utf-8")
        self.assertIn("CC BY 4.0", provenance)
        self.assertIn(candidate["doi"], provenance)
        self.assertIn("BERGEN: A Benchmarking Library for Retrieval-Augmented Generation", visible_reading)
        self.assertIn("Acquisition: replay", reading)
        self.assertIn("Locator: abstract [", reading)
        for relative in result["paths"]:
            output = (ROOT / relative).resolve()
            self.assertTrue(output.is_relative_to(self.state.resolve()))
            self.assertTrue(output.read_text(encoding="utf-8"))
        brief = store.brief_path(summary.run_id).read_text(encoding="utf-8")
        self.assertIn("rejected_3: failed (record_rejected)", brief)
        events = store.get_events(summary.run_id)
        self.assertEqual([e.sequence for e in events], list(range(1, len(events) + 1)))
        self.assertEqual(events[-1].code, "run_partial")
        again = self.replay()
        self.assertNotEqual(again["run_id"], result["run_id"])
        self.assertEqual(again["counts"],
                         {"duplicate": 1, "partial": 1, "needs_review": 1, "failed": 1})
        self.assertEqual(len(store.committed_records()), 1)
        self.assertTrue((self.state / "reading-list.md").read_text(encoding="utf-8") == reading,
                        "repeat run changed the rendered reading list")
        status = self.command("status", "--state-dir", self.state,
                              "--run-id", result["run_id"])
        self.assertEqual(status, result)
        stop = self.command("stop", "--state-dir", self.state,
                            "--run-id", result["run_id"])
        self.assertFalse(stop["stop_requested"])
        self.assertEqual(stop["state"], "partial")

    def test_truncation_and_failed_run_exit_codes(self):
        # A one-record bound remains explicitly partial on both runs.
        config = self.config('topic="Synthetic"\nquery="Synthetic"\nmax_items=1\n')
        first = self.replay(config)
        self.assertEqual(first["counts"], {"partial": 1})
        # Truncated discovery remains partial even when the only candidate is duplicate.
        second = self.replay(config)
        self.assertEqual(second["state"], "partial")
        self.assertEqual(second["counts"], {"duplicate": 1})
        # Too small a byte bound causes a real discovery failure without source output.
        config = self.config('topic="Synthetic"\nquery="Synthetic"\nmax_bytes=1\n')
        failed = self.replay(config, expected=1)
        self.assertEqual(failed["state"], "failed")
        self.assertIn("discovery_failed",
                      [i.code for i in SQLiteStore(self.state).get_summary(failed["run_id"]).issues])

    def test_durable_stop_and_incomplete_status_without_timing_claim(self):
        store = SQLiteStore(self.state)
        run_id = store.start_run(RunConfig("Synthetic", "Synthetic", state_root=self.state))
        status = self.command("status", "--state-dir", self.state, "--run-id", run_id)
        self.assertTrue(status["incomplete"])
        self.assertEqual(status["state"], "running")
        stopped = self.command("stop", "--state-dir", self.state, "--run-id", run_id)
        self.assertTrue(stopped["stop_requested"])
        self.assertTrue(store.stop_requested(run_id))
        repeated = self.command("stop", "--state-dir", self.state, "--run-id", run_id)
        self.assertFalse(repeated["stop_requested"])
        summary = store.finish_run(run_id, RunState.SUCCEEDED)
        self.assertEqual(summary.state, RunState.CANCELLED)
        status = self.command("status", "--state-dir", self.state, "--run-id", run_id)
        self.assertEqual(status["state"], "cancelled")
        self.assertFalse(status["incomplete"])

    def test_sanitized_errors_and_operator_path_confinement(self):
        config = self.config('topic="DO NOT PRINT THIS RAW TEXT"\nquery=\n')
        self.assertEqual(self.replay(config, expected=1), {"error": "operation_failed"})
        self.assertFalse(self.state.exists())
        config = self.config('topic="Synthetic"\nquery="Synthetic"\noutput_path="../escape"\n')
        self.assertEqual(self.replay(config, expected=1), {"error": "operation_failed"})
        result = self.command("status", "--state-dir", self.state,
                              "--run-id", "../../escape", expected=1)
        self.assertEqual(result, {"error": "operation_failed"})
        self.assertFalse(self.state.exists())
        self.command("run", "--mode", "replay", "--config", ROOT / "config/topic.toml",
                     "--state-dir", ROOT.parent / "outside-state", expected=1)

    def test_real_runner_success_and_precancelled_exit_codes(self):
        # Original empty replay exercises success. Pre-cancellation exercises the
        # real runner without timing assumptions or a fake blocked worker.
        fixture = self.root / "replay.json"
        fixture.write_text('{"schema_version": 1, "records": []}', encoding="utf-8")
        for cancelled, expected in ((False, 0), (True, 130)):
            with self.subTest(cancelled=cancelled):
                acquisition = ReplayAcquisition(self.root)
                token = CancelToken()
                if cancelled:
                    token.cancel()
                output = StringIO()
                with patch.object(cli, "ReplayAcquisition", return_value=acquisition), patch.object(
                        cli, "CancelToken", return_value=token), redirect_stdout(output):
                    code = cli.main(["run", "--mode", "replay", "--config",
                                     str(ROOT / "config/topic.toml"),
                                     "--state-dir", str(self.state)])
                self.assertEqual(code, expected)
                result = json.loads(output.getvalue())
                self.assertEqual(result["state"], "cancelled" if cancelled else "succeeded")
                summary = SQLiteStore(self.state).get_summary(result["run_id"])
                self.assertIsNotNone(summary.finished_at)
                self.assertEqual(summary.state.value, result["state"])


if __name__ == "__main__":
    unittest.main()
