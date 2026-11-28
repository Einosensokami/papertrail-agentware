import subprocess
import sys
from time import monotonic, sleep
import unittest

from tests import _bootstrap  # noqa: F401
from papertrail.contracts import RunState
from papertrail.workflow import SQLiteStore
from tests.workflow.helpers import temporary_state


class CrossProcessStopTests(unittest.TestCase):
    def test_controlled_blocked_worker_stop_and_committed_retention(self):
        with temporary_state() as root:
            process = subprocess.Popen(
                [sys.executable, "-m", "tests.workflow.worker", str(root)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            try:
                deadline = monotonic() + 5
                while not (root / "blocked").exists():
                    if process.poll() is not None:
                        self.fail("controlled worker exited before blocking")
                    if monotonic() >= deadline:
                        self.fail("controlled worker did not block within test bound")
                    sleep(.01)
                store = SQLiteStore(root)
                run_id = store.active_run_id()
                self.assertIsNotNone(run_id)
                self.assertEqual(len(store.committed_records()), 1)
                started = monotonic()
                self.assertTrue(store.request_stop(run_id))
                acknowledged = monotonic() - started
                self.assertLessEqual(acknowledged, 1.0)
                self.assertFalse(store.request_stop(run_id))
                self.assertEqual(process.wait(timeout=5), 0)
                terminated = monotonic() - started
                self.assertLessEqual(terminated, 5.0)
                summary = store.get_summary(run_id)
                self.assertEqual(summary.state, RunState.CANCELLED)
                self.assertEqual(dict(summary.counts), {"added": 1, "cancelled": 1})
                self.assertEqual(len(store.committed_records()), 1)
                events = store.get_events(run_id)
                self.assertEqual([event.sequence for event in events], list(range(1, len(events) + 1)))
                self.assertEqual(events[-1].code, "run_cancelled")
                stop_index = next(i for i, event in enumerate(events) if event.code == "stop_requested")
                # Cancellation outcomes are bookkeeping, not new paper commits.
                for event in events[stop_index + 1:]:
                    self.assertNotEqual(event.code, "item_committed")
                    self.assertFalse(any(key in ("added", "updated", "partial") for key, _ in event.metrics))
                print(f"controlled stop: acknowledgment={acknowledged:.4f}s terminal/exit={terminated:.4f}s")
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)
