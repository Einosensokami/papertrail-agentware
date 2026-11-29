"""One-line launcher for PaperTrail.

Run `python run.py` with no arguments to launch the local web workbench and
open it in your browser, or pass any `papertrail` CLI subcommand and flags.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from papertrail.cli import main  # noqa: E402


def resolve_argv(argv: list[str]) -> list[str]:
    """Default empty invocations to launching the local web workbench."""
    if not argv:
        return ["serve", "--state-dir", "var/web-demo", "--port", "8765", "--open"]
    return list(argv)


if __name__ == "__main__":
    raise SystemExit(main(resolve_argv(sys.argv[1:])))
