"""SQLite state with serialized item commits and durable stop requests.

SQLiteStore owns its database and generated paths under state_root. An unfinished
run keeps the active-run lease until an operator explicitly resolves it; automatic
crash recovery is deliberately outside this interface. Connections are short lived,
so independent processes observe committed stop requests without sharing objects.
"""

from contextlib import contextmanager
from dataclasses import asdict
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from papertrail.contracts import (
    AuditEvent, Availability, Candidate, CancelledError, EvidenceState, IdentityDecision, IdentityState,
    ItemOutcome, ItemState, RunConfig, RunState, RunSummary, ValidationIssue,
)
from .identity import IdentityRecord, resolve_identity, source_identity
from .trace import utc_now, validate_event


FIELDS = ("research_question", "method", "data", "results", "limitations")
BOUNDS = ("max_items", "max_bytes", "max_pages", "max_text_chars",
          "timeout_seconds", "deadline_seconds")
TERMINAL = frozenset({"succeeded", "partial", "failed", "cancelled"})


class ActiveRunError(RuntimeError):
    """A running or incomplete run already owns this state root."""


class IdentityChangedError(RuntimeError):
    """Identity no longer matches the decision supplied for this item."""


def _json(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"))


def _check_components(path):
    for component in (path, *path.parents):
        if component.is_symlink() or getattr(component, "is_junction", lambda: False)():
            raise ValueError("state path contains a link")


class SQLiteStore:
    def __init__(self, state_root):
        self.root = Path(state_root).absolute()
        _check_components(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.root = self.root.resolve()
        self.database = self.confined_path("papertrail.sqlite3")
        with self._connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs(
                    run_id TEXT PRIMARY KEY, state TEXT NOT NULL,
                    config TEXT NOT NULL, started TEXT NOT NULL, finished TEXT,
                    issues TEXT NOT NULL DEFAULT '[]',
                    truncated INTEGER NOT NULL DEFAULT 0,
                    outputs TEXT NOT NULL DEFAULT '[]');
                CREATE UNIQUE INDEX IF NOT EXISTS one_active_run
                    ON runs((1)) WHERE state IN ('queued', 'running');
                CREATE TABLE IF NOT EXISTS versions(
                    id INTEGER PRIMARY KEY, paper_key TEXT NOT NULL,
                    source_base TEXT NOT NULL, source_version TEXT NOT NULL,
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    candidate TEXT NOT NULL, document TEXT NOT NULL,
                    extraction TEXT NOT NULL,
                    UNIQUE(source_base, source_version));
                CREATE TABLE IF NOT EXISTS outcomes(
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    record_id TEXT NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY(run_id, record_id));
                CREATE TABLE IF NOT EXISTS events(
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    sequence INTEGER NOT NULL, timestamp TEXT NOT NULL,
                    code TEXT NOT NULL, metrics TEXT NOT NULL,
                    PRIMARY KEY(run_id, sequence));
                CREATE TABLE IF NOT EXISTS stops(
                    run_id TEXT PRIMARY KEY REFERENCES runs(run_id),
                    requested TEXT NOT NULL);
            """)

    def confined_path(self, relative):
        relative = Path(relative)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("path is outside state root")
        path = self.root / relative
        _check_components(path)
        if not path.resolve().is_relative_to(self.root):
            raise ValueError("path is outside state root")
        return path

    @contextmanager
    def _connection(self):
        path = self.confined_path("papertrail.sqlite3")
        for suffix in ("-journal", "-wal", "-shm"):
            self.confined_path(path.name + suffix)
        db = sqlite3.connect(path, timeout=.5, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
        finally:
            db.close()

    @contextmanager
    def _transaction(self):
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def _run(self, db, run_id):
        row = db.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if row is None:
            raise KeyError("unknown run")
        return row

    def _event(self, db, run_id, code, metrics=()):
        sequence = db.execute(
            "SELECT COALESCE(MAX(sequence),0)+1 FROM events WHERE run_id=?", (run_id,)
        ).fetchone()[0]
        event = AuditEvent(run_id, sequence, utc_now(), code, metrics)
        validate_event(event)
        db.execute("INSERT INTO events VALUES(?,?,?,?,?)",
                   (run_id, sequence, event.timestamp, code, _json(metrics)))

    def start_run(self, config: RunConfig) -> str:
        if config.state_root.absolute().resolve() != self.root:
            raise ValueError("config and store state roots differ")
        run_id = uuid4().hex
        with self._transaction() as db:
            try:
                db.execute("INSERT INTO runs(run_id,state,config,started) VALUES(?,?,?,?)",
                           (run_id, "running", _json({
                               "topic": config.topic, "query": config.query, "adapter": config.adapter,
                               "acquisition_mode": config.acquisition_mode.value,
                               "extraction_mode": config.extraction_mode.value,
                               "bounds": [(key, getattr(config, key)) for key in BOUNDS],
                           }), utc_now()))
            except sqlite3.IntegrityError:
                raise ActiveRunError("state root has an active or incomplete run") from None
            self._event(db, run_id, "run_started")
        return run_id

    def _records(self, db):
        return [IdentityRecord(row["paper_key"], Candidate(**json.loads(row["candidate"])))
                for row in db.execute("SELECT paper_key,candidate FROM versions ORDER BY id")]

    def resolve(self, candidate):
        with self._connection() as db:
            return resolve_identity(candidate, self._records(db))

    def _check_commit(self, db, run_id, cancel):
        if cancel is not None:
            cancel.raise_if_cancelled()
        if db.execute("SELECT 1 FROM stops WHERE run_id=?", (run_id,)).fetchone():
            raise CancelledError("operation cancelled")
        if self._run(db, run_id)["state"] != "running":
            raise ValueError("run is not running")

    def record_item(self, run_id, outcome, document=None, validated_extraction=None, *, cancel=None):
        """Persist one outcome, optional validated evidence, and event atomically.

        Identity is resolved again inside the write transaction. Exceptions or
        observed cancellation roll back every item write, including its event.
        """
        if cancel is not None:
            cancel.raise_if_cancelled()
        with self._transaction() as db:
            self._check_commit(db, run_id, cancel)
            if document is not None:
                decision = resolve_identity(document.candidate, self._records(db))
                if outcome.identity != decision:
                    raise IdentityChangedError("identity changed before commit")
            if outcome.state in (ItemState.ADDED, ItemState.UPDATED) or (
                outcome.state is ItemState.PARTIAL and validated_extraction is not None
            ):
                if document is None or validated_extraction is None:
                    raise ValueError("paper commits require validated evidence")
                if decision.state not in (IdentityState.NEW, IdentityState.REVISION):
                    raise ValueError("identity does not permit a paper commit")
                if outcome.state is ItemState.ADDED and decision.state is not IdentityState.NEW:
                    raise ValueError("added outcome requires a new identity")
                if outcome.state is ItemState.UPDATED and decision.state is not IdentityState.REVISION:
                    raise ValueError("updated outcome requires a revision")
                if outcome.state in (ItemState.ADDED, ItemState.UPDATED) and (
                    document.availability is not Availability.FULLTEXT or
                    any(getattr(validated_extraction, field).state is not EvidenceState.SUPPORTED for field in FIELDS)
                ):
                    raise ValueError("incomplete coverage requires a partial outcome")
                self._check_evidence(document, validated_extraction)
                base, version = source_identity(document.candidate)
                db.execute(
                    "INSERT INTO versions(paper_key,source_base,source_version,run_id,candidate,document,extraction)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (decision.keys[0], base, version, run_id, _json(asdict(document.candidate)),
                     _json(asdict(document)), _json(asdict(validated_extraction))),
                )
            db.execute("INSERT INTO outcomes VALUES(?,?,?)",
                       (run_id, outcome.record_id, _json(asdict(outcome))))
            metrics = ((outcome.state.value, 1),)
            if validated_extraction is not None:
                metrics += (("used_model", validated_extraction.mode.value == "model_assisted"),
                            ("used_fallback", validated_extraction.fallback_reason is not None))
            self._event(db, run_id, "item_committed", metrics)
            self._check_commit(db, run_id, cancel)

    @staticmethod
    def _check_evidence(document, extraction):
        segments = {segment.locator: segment.text for segment in document.segments}
        if len(segments) != len(document.segments):
            raise ValueError("duplicate segment locator")
        allowed_urls = {*document.candidate.urls, document.candidate.source_url}
        for name in FIELDS:
            for span in getattr(extraction, name).spans:
                text = segments.get(span.locator)
                if (not document.digest or span.document_digest != document.digest or
                    span.source_id != document.candidate.source_id or
                    span.source_url not in allowed_urls or text is None or
                    span.end > len(text) or text[span.start:span.end] != span.quote):
                    raise ValueError("evidence does not match canonical document")

    def append_event(self, event):
        validate_event(event)
        with self._transaction() as db:
            self._run(db, event.run_id)
            expected = db.execute(
                "SELECT COALESCE(MAX(sequence),0)+1 FROM events WHERE run_id=?", (event.run_id,)
            ).fetchone()[0]
            if event.sequence != expected:
                raise ValueError("event sequence is not next")
            db.execute("INSERT INTO events VALUES(?,?,?,?,?)",
                       (event.run_id, event.sequence, event.timestamp, event.code, _json(event.metrics)))

    def active_run_id(self):
        with self._connection() as db:
            row = db.execute("SELECT run_id FROM runs WHERE state IN ('queued','running')").fetchone()
            return row[0] if row else None

    def record_pending(self, run_id, outcomes):
        """Record interrupted outcomes without adding evidence after cancellation."""
        with self._transaction() as db:
            if self._run(db, run_id)["state"] != "running":
                raise ValueError("run is not running")
            for outcome in outcomes:
                if outcome.state not in (ItemState.FAILED, ItemState.CANCELLED):
                    raise ValueError("interrupted outcome required")
                db.execute("INSERT INTO outcomes VALUES(?,?,?)",
                           (run_id, outcome.record_id, _json(asdict(outcome))))
                self._event(db, run_id, "item_interrupted", ((outcome.state.value, 1),))

    def request_stop(self, run_id) -> bool:
        """True for a new durable request; False for repeats or terminal runs."""
        with self._transaction() as db:
            if self._run(db, run_id)["state"] != "running":
                return False
            inserted = db.execute("INSERT OR IGNORE INTO stops VALUES(?,?)",
                                  (run_id, utc_now())).rowcount
            if inserted:
                self._event(db, run_id, "stop_requested")
            return bool(inserted)

    def stop_requested(self, run_id):
        with self._connection() as db:
            self._run(db, run_id)
            return db.execute("SELECT 1 FROM stops WHERE run_id=?", (run_id,)).fetchone() is not None

    def finish_run(self, run_id, state, *, issues=(), truncated=False, output_paths=()):
        """Finalize once after rendering; a persisted stop takes precedence."""
        state = RunState(state)
        if state.value not in TERMINAL:
            raise ValueError("terminal state required")
        paths = []
        for path in output_paths:
            path = Path(path).absolute()
            if not path.is_relative_to(self.root):
                raise ValueError("output is outside state root")
            paths.append(str(self.confined_path(path.relative_to(self.root))))
        # Do not retain arbitrary adapter issue codes or references in diagnostics.
        allowed_issues = {"discovery_issues", "deadline_exceeded", "discovery_failed",
                          "store_failed", "render_failed"}
        if any(code not in allowed_issues for code in issues):
            raise ValueError("unsupported workflow issue")
        safe_issues = [ValidationIssue(code) for code in dict.fromkeys(issues)]
        with self._transaction() as db:
            if self._run(db, run_id)["state"] != "running":
                raise ValueError("run already finalized")
            if db.execute("SELECT 1 FROM stops WHERE run_id=?", (run_id,)).fetchone():
                state = RunState.CANCELLED
            counts = self._counts(db, run_id)
            if state is RunState.SUCCEEDED and (
                truncated or safe_issues or any(counts.get(s.value, 0) for s in (
                    ItemState.PARTIAL, ItemState.NEEDS_REVIEW, ItemState.FAILED, ItemState.CANCELLED))
            ):
                state = RunState.PARTIAL
            db.execute("UPDATE runs SET state=?,finished=?,issues=?,truncated=?,outputs=? WHERE run_id=?",
                       (state.value, utc_now(), _json([asdict(i) for i in safe_issues]),
                        int(truncated), _json(paths), run_id))
            self._event(db, run_id, "run_" + state.value, (("items", sum(counts.values())),))
        return self.get_summary(run_id)

    def _counts(self, db, run_id):
        counts = {}
        for row in db.execute("SELECT payload FROM outcomes WHERE run_id=?", (run_id,)):
            state = json.loads(row[0])["state"]
            counts[state] = counts.get(state, 0) + 1
        return counts

    def get_summary(self, run_id):
        with self._connection() as db:
            row = self._run(db, run_id)
            config = json.loads(row["config"])
            return RunSummary(
                run_id, row["state"], config["acquisition_mode"], config["extraction_mode"],
                row["started"], row["finished"],
                tuple(sorted(self._counts(db, run_id).items())),
                tuple(ValidationIssue(**item) for item in json.loads(row["issues"])),
                bool(row["truncated"]), tuple(Path(p) for p in json.loads(row["outputs"])),
                tuple(tuple(pair) for pair in config["bounds"]),
            )

    def get_events(self, run_id):
        with self._connection() as db:
            self._run(db, run_id)
            return tuple(AuditEvent(row["run_id"], row["sequence"], row["timestamp"], row["code"],
                                    tuple(tuple(pair) for pair in json.loads(row["metrics"])))
                         for row in db.execute("SELECT * FROM events WHERE run_id=? ORDER BY sequence", (run_id,)))

    def get_outcomes(self, run_id):
        with self._connection() as db:
            self._run(db, run_id)
            result = []
            for row in db.execute("SELECT payload FROM outcomes WHERE run_id=? ORDER BY rowid", (run_id,)):
                data = json.loads(row[0])
                if data["identity"] is not None:
                    data["identity"] = IdentityDecision(**data["identity"])
                result.append(ItemOutcome(**data))
            return tuple(result)

    def committed_records(self):
        """Private reading output only: never use these rows as diagnostic traces."""
        with self._connection() as db:
            return tuple(dict(row) for row in db.execute("SELECT versions.*,runs.config AS run_config FROM versions JOIN runs USING(run_id) ORDER BY versions.id"))

    def brief_path(self, run_id):
        if not re.fullmatch(r"[a-f0-9]{32}", run_id):
            raise ValueError("invalid generated run id")
        return self.confined_path(Path("runs") / run_id / "brief.md")

    def list_runs(self, limit: int = 25):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        with self._connection() as db:
            rows = db.execute("SELECT run_id FROM runs ORDER BY rowid DESC LIMIT ?", (limit,)).fetchall()
        return tuple(self.get_summary(row["run_id"]) for row in rows)

    def version_count(self) -> int:
        with self._connection() as db:
            return int(db.execute("SELECT COUNT(*) FROM versions").fetchone()[0])
