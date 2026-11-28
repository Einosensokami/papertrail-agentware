"""Controlled local blocked worker used only by workflow cancellation tests."""

from pathlib import Path
import sys
from time import sleep

from tests import _bootstrap  # noqa: F401
from papertrail.contracts import RunConfig
from papertrail.workflow import SQLiteStore, run_once
from tests.workflow.helpers import Acquisition, Extractor, Validator, candidate


def main(root):
    root = Path(root)
    first = candidate(doi="10.1234/first")
    second = candidate("second", "Unrelated blocked synthetic study")
    store = SQLiteStore(root)

    class BlockedExtractor(Extractor):
        def extract(self, document, cancel):
            if document.candidate == second:
                store.confined_path("blocked").write_text("ready", encoding="utf-8")
                while True:
                    cancel.raise_if_cancelled()
                    sleep(.01)
            return super().extract(document, cancel)

    run_once(RunConfig("topic", "query", state_root=root, deadline_seconds=10),
             Acquisition((first, second)), BlockedExtractor(), Validator(), store)


if __name__ == "__main__":
    main(sys.argv[1])
