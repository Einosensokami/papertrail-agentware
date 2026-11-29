"""Replay and bounded metadata CLI. Diagnostics never include source text."""

import argparse
import json
from pathlib import Path
import re
import signal
import tomllib

from . import __version__
from .contracts import AcquisitionMode, CancelToken, ExtractionMode, RunConfig, RunState
from .documents.arxiv import ArxivAcquisition, validate_config
from .documents import network
from .documents.evidence import EvidenceValidator
from .documents.model_adapter import select_extractor
from .documents.replay import ReplayAcquisition
from .workflow import SQLiteStore, run_once

ROOT = Path(__file__).resolve().parents[2]
EXIT_CODES = {RunState.SUCCEEDED: 0, RunState.PARTIAL: 2,
              RunState.FAILED: 1, RunState.CANCELLED: 130}
BOUNDS = {"max_items", "max_bytes", "max_pages", "max_text_chars",
          "timeout_seconds", "deadline_seconds"}


def _confined(value):
    """Operator paths stay in this checkout; reject links before resolution."""
    path = Path(value).absolute()
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError("unsafe_path")
    path = path.resolve()
    if not path.is_relative_to(ROOT) or path == ROOT:
        raise ValueError("unsafe_path")
    return path


def build_parser():
    parser = argparse.ArgumentParser(
        prog="papertrail", description="Replay literature monitor and bounded live metadata check.")
    parser.add_argument("--version", action="version", version=f"papertrail {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Offline replay; never fresh/live discovery")
    run.add_argument("--mode", choices=("replay",), required=True)
    run.add_argument("--config", required=True)
    run.add_argument("--state-dir", required=True)
    live = commands.add_parser("discover", help="One bounded arXiv metadata/abstract check")
    live.add_argument("--mode", choices=("live",), required=True)
    live.add_argument("--metadata-only", action="store_true", required=True)
    for name, value in (("max-items", 3), ("max-requests", 1), ("retries", 0),
                        ("request-timeout", 10), ("deadline", 15)):
        live.add_argument("--" + name, type=int, choices=(value,), required=True)
    live.add_argument("--config", required=True)
    live.add_argument("--state-dir", required=True)
    for command in ("status", "stop"):
        child = commands.add_parser(command)
        child.add_argument("--state-dir", required=True)
        child.add_argument("--run-id", required=True)
    serve = commands.add_parser("serve", help="Local-only web workbench and file-upload API (127.0.0.1)")
    serve.add_argument("--host", choices=("127.0.0.1",), default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--config", default="config/topic.toml")
    serve.add_argument("--state-dir", default="var/web-demo")
    serve.add_argument("--open", action="store_true", help="Open the local workbench URL in your browser")
    watch = commands.add_parser("watch", help="Autonomous bounded inbox watcher until interrupted")
    watch.add_argument("--config", default="config/topic.toml")
    watch.add_argument("--state-dir", default="var/watch-demo")
    watch.add_argument("--interval", type=float, default=3.0)
    return parser


def _config(filename, state, live=False):
    path = _confined(filename)
    with path.open("rb") as stream:
        raw = stream.read(65_537)
    if len(raw) > 65_536:
        raise ValueError("config_limit")
    values = tomllib.loads(raw.decode("utf-8"))
    allowed = BOUNDS | {"topic", "query", "acquisition_mode", "extraction_mode", "adapter"}
    if set(values) - allowed:
        raise ValueError("invalid_config")
    mode = values.pop("acquisition_mode", "replay")
    if mode not in (("replay", "live") if live else ("replay",)):
        raise ValueError("unsupported_mode")
    # Include all four offline demo records: excerpt and synthetic edge cases.
    values.setdefault("max_items", 3 if live else 4)
    config = RunConfig(**values, state_root=state,
                       acquisition_mode=AcquisitionMode.LIVE if live else AcquisitionMode.REPLAY)
    select_extractor(config)  # Validate explicit mode/adapter selection before state writes.
    if live:
        validate_config(config)
    return config


def _summary(summary, store):
    if not re.fullmatch(r"[a-f0-9]{32}", summary.run_id):
        raise ValueError("invalid_run_id")
    paths = []
    for path in summary.output_paths:
        relative = path.relative_to(store.root)
        paths.append(str(store.confined_path(relative).relative_to(ROOT)))
    return {"run_id": summary.run_id, "state": summary.state.value,
            "mode": summary.acquisition_mode.value,
            "extraction": summary.extraction_mode.value,
            "counts": dict(summary.counts), "paths": paths,
            "incomplete": summary.finished_at is None}


def _live_evidence(acquisition):
    # Explicit structural allowlist: no source titles, abstracts, or quotes.
    fields = ("timestamp_utc", "query", "endpoint", "provenance", "status", "error_code",
              "request_count", "http_status", "byte_count", "result_count",
              "candidate_count", "rejection_count", "digest", "truncated", "bounds")
    result = {name: acquisition.metrics[name] for name in fields}
    result["g2_status"] = "not_assessed"
    result["request_count_semantics"] = "HTTP GET attempts after verified TLS connection"
    path = network.safe_path(ROOT / "evidence" / "live-metadata.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    network.safe_path(path)
    temporary = network.safe_path(path.with_suffix(".tmp"))
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
        network.safe_path(path)
        temporary.replace(path)
    finally:
        if temporary.exists():
            network.safe_path(temporary).unlink()
    return result


def main(argv=None, *, transports=None):
    args = build_parser().parse_args(argv)
    try:
        state = _confined(args.state_dir)
        if args.command == "serve":
            import threading
            import webbrowser
            from .web import create_server

            server = create_server(
                _confined(ROOT / "web"),
                _confined(args.config),
                state,
                host=args.host,
                port=args.port,
            )
            url = f"http://{args.host}:{server.server_port}"
            print(
                json.dumps(
                    {
                        "listening": url,
                        "mode": "local_interactive",
                        "live_discovery_enabled": False,
                    },
                    sort_keys=True,
                    ensure_ascii=True,
                ),
                flush=True,
            )
            if args.open:
                timer = threading.Timer(0.25, webbrowser.open, args=(url,))
                timer.daemon = True
                timer.start()
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
            return 0
        if args.command == "watch":
            import threading
            from .workflow.watcher import InboxWatcher

            if not (1.0 <= args.interval <= 300.0):
                raise ValueError("invalid_interval")
            config = _config(args.config, state, live=False)
            watcher = InboxWatcher(
                state / "inbox",
                lambda: _config(args.config, state, live=False),
                state,
            )
            stop_event = threading.Event()
            previous = signal.signal(signal.SIGINT, lambda *_: stop_event.set())
            print(
                json.dumps(
                    {
                        "watching": str((state / "inbox").relative_to(ROOT)),
                        "extraction_mode": config.extraction_mode.value,
                        "interval_seconds": args.interval,
                    },
                    sort_keys=True,
                    ensure_ascii=True,
                ),
                flush=True,
            )
            try:
                while not stop_event.is_set():
                    cycle = watcher.run_cycle(config.extraction_mode)
                    if cycle is not None:
                        print(json.dumps(cycle, sort_keys=True, ensure_ascii=True), flush=True)
                    stop_event.wait(args.interval)
            except KeyboardInterrupt:
                pass
            finally:
                watcher.stop()
                signal.signal(signal.SIGINT, previous)
            return 0
        if args.command in ("run", "discover"):
            live = args.command == "discover"
            if live and state != _confined(ROOT / "var" / "live-check"):
                raise ValueError("live_state_required")
            config = _config(args.config, state, live=live)
            acquisition = (ArxivAcquisition() if live else
                           ReplayAcquisition(_confined(ROOT / "fixtures" / "demo")))
            effective_transports = transports
            if (
                not live
                and effective_transports is None
                and config.extraction_mode is ExtractionMode.MODEL_ASSISTED
                and config.adapter == "openai"
            ):
                from .documents.openai_transport import build_openai_transports

                effective_transports = build_openai_transports()
            store = SQLiteStore(state)
            cancel = CancelToken()
            previous = signal.signal(signal.SIGINT, lambda *_: cancel.cancel())
            try:
                summary = run_once(config, acquisition, select_extractor(config, effective_transports),
                                   EvidenceValidator(), store, cancel)
            finally:
                signal.signal(signal.SIGINT, previous)
            result = _summary(summary, store)
            if live:
                result["metadata_check"] = _live_evidence(acquisition)
            code = EXIT_CODES[summary.state]
        else:
            if not re.fullmatch(r"[a-f0-9]{32}", args.run_id):
                raise ValueError("invalid_run_id")
            # Status/stop typos must not create a state directory or database.
            database = _confined(state / "papertrail.sqlite3")
            if not database.is_file():
                raise ValueError("unknown_state")
            store = SQLiteStore(state)
            accepted = store.request_stop(args.run_id) if args.command == "stop" else None
            result = _summary(store.get_summary(args.run_id), store)
            if accepted is not None:
                result["stop_requested"] = accepted
            code = 0  # Control command success is independent of run state.
        print(json.dumps(result, sort_keys=True, ensure_ascii=True))
        return code
    except KeyboardInterrupt:
        print('{"error": "cancelled"}')
        return 130
    except Exception:
        print('{"error": "operation_failed"}')
        return 1
