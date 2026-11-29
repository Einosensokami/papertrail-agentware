"""Tests for the autonomous InboxWatcher and emergency stop kill switch."""

import json
from pathlib import Path
import shutil
import time
import unittest
from uuid import uuid4

from tests import _bootstrap  # noqa: F401
from papertrail.contracts import ExtractionMode, RunConfig
from papertrail.workflow import SQLiteStore
from papertrail.workflow.watcher import InboxWatcher


class InboxWatcherTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parent / ("watch_scratch_" + uuid4().hex)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        self.state = self.root / "state"
        self.inbox = self.state / "inbox"

    def _loader(self):
        return RunConfig("Watch Test", "Watch Test", state_root=self.state)

    def test_watcher_discovers_new_files_ignores_unsafe_and_deduplicates(self):
        watcher = InboxWatcher(self.inbox, self._loader, self.state)
        self.assertIsNone(watcher.run_cycle())

        (self.inbox / "note.md").write_text(
            "# Synthetic Watch Note\n"
            "Research question: We ask whether watching an inbox works.\n",
            encoding="utf-8",
        )
        (self.inbox / "list.json").write_text(
            json.dumps([{"id": "watch:1", "title": "Watch JSON Paper", "abstract": "Method: We use a poll loop."}]),
            encoding="utf-8",
        )
        # Ignored unsafe / unsupported files
        (self.inbox / "EXPECTED.md").write_text("forbidden", encoding="utf-8")
        (self.inbox / "archive.zip").write_bytes(b"PK")

        cycle1 = watcher.run_cycle(ExtractionMode.DETERMINISTIC)
        self.assertIsNotNone(cycle1)
        self.assertEqual(cycle1["files_count"], 2)
        self.assertEqual(cycle1["run_state"], "partial")

        store = SQLiteStore(self.state)
        self.assertEqual(store.version_count(), 2)

        # Second cycle with no new/changed files does not re-run.
        self.assertIsNone(watcher.run_cycle(ExtractionMode.DETERMINISTIC))
        status = watcher.status()
        self.assertEqual(status["files_processed"], 2)
        self.assertEqual(status["last_run_id"], cycle1["run_id"])

    def test_background_start_and_kill_switch_stop(self):
        watcher = InboxWatcher(self.inbox, self._loader, self.state)
        (self.inbox / "auto.md").write_text(
            "# Auto Paper\nResults: We find autonomous watching works.\n",
            encoding="utf-8",
        )
        started = watcher.start(extraction_mode=ExtractionMode.DETERMINISTIC, interval_seconds=1.0)
        self.assertEqual(started["state"], "watching")

        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            if watcher.status()["files_processed"] == 1:
                break
            time.sleep(0.05)

        stopped = watcher.stop()
        self.assertEqual(stopped["state"], "stopped")
        self.assertEqual(stopped["files_processed"], 1)
        self.assertEqual(SQLiteStore(self.state).version_count(), 1)


if __name__ == "__main__":
    unittest.main()
