"""Focused invariants for the frozen schema-v1 contracts."""

import unittest
from dataclasses import FrozenInstanceError
import shutil
import subprocess
import tempfile
from pathlib import Path

from tests import _bootstrap  # noqa: F401

from papertrail.contracts import (
    AcquisitionMode,
    Availability,
    CanonicalSegment,
    Candidate,
    Document,
    EvidenceState,
    FieldEvidence,
    IdentityDecision,
    ItemState,
    ItemOutcome,
    PaperExtraction,
    RunConfig,
    RunState,
    RunSummary,
    SourceSpan,
    DiscoveryBatch,
    RecordIssue,
    AuditEvent,
    IdentityState,
)


class ContractV1Tests(unittest.TestCase):
    def test_codes_and_reasons_reject_hostile_free_form_text(self):
        for code in ("Paper title: leaked", "UPPER", "bad-code", "x" * 65, "é"):
            with self.subTest(code=code), self.assertRaises(ValueError):
                RecordIssue(code)
        with self.assertRaises(TypeError):
            IdentityDecision(state=IdentityState.NEW, reason="source text")
        with self.assertRaises(ValueError):
            IdentityDecision(state=IdentityState.NEW, reason_code="Source abstract")
        with self.assertRaises(ValueError):
            ItemOutcome(record_id="r", state=ItemState.FAILED, reason_code="Traceback: secret")
        with self.assertRaises(ValueError):
            FieldEvidence(reason="a raw quoted source excerpt")

    def test_audit_metrics_are_bounded_numeric_and_have_safe_unique_keys(self):
        for metrics in (
            (("raw_text", "source text"),), (("nan", float("nan")),),
            (("bad-key", 1),), (("count", True), ("count", 2)),
            tuple((f"m{i}", i) for i in range(33)),
        ):
            with self.subTest(metrics=metrics), self.assertRaises((TypeError, ValueError)):
                AuditEvent("run", 1, "2026-11-28T00:00:00Z", "started", metrics)
        for seq in (0, True, 1.5):
            with self.subTest(sequence=seq), self.assertRaises(ValueError):
                AuditEvent("run", seq, "2026-11-28T00:00:00Z", "started")
        AuditEvent("run", 1, "2026-11-28T00:00:00Z", "started", (("count_1", 2.5), ("ok", False)))

    def test_timestamps_require_utc_and_timezone_awareness(self):
        for stamp in ("2026-11-28T00:00:00", "2026-11-28", "2026-11-28T08:00:00+08:00", "not a timestamp"):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                RunSummary("run", RunState.RUNNING, AcquisitionMode.REPLAY, "deterministic", stamp)
            with self.subTest(event_stamp=stamp), self.assertRaises(ValueError):
                AuditEvent("run", 1, stamp, "started")
        with self.assertRaises(ValueError):
            RunSummary("run", RunState.SUCCEEDED, AcquisitionMode.REPLAY, "deterministic", "2026-11-28T00:00:00Z", "2026-11-27T00:00:00Z")

    def test_candidate_version_provenance_and_collection_types(self):
        candidate = Candidate("id", "title", source_version="v2", source_url="https://example.test/a", pdf_url="https://example.test/a.pdf", authors=["A"])
        self.assertEqual(candidate.authors, ("A",))
        self.assertEqual(candidate.source_version, "v2")
        for kwargs in (
            {"source_version": ""}, {"authors": "Alice"}, {"urls": "https://example.test"},
            {"authors": (1,)}, {"doi": 4}, {"abstract": 3}, {"published_date": 2},
            {"source_url": 9}, {"pdf_url": 9}, {"title": "x" * 1001},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises((TypeError, ValueError)):
                Candidate("id", "title", **kwargs)
        with self.assertRaises(ValueError):
            DiscoveryBatch("source", "", candidates=())
        with self.assertRaises(TypeError):
            DiscoveryBatch("source", "v1", candidates="bad")

    def test_nested_collections_and_record_indexes_validate_members(self):
        candidate = Candidate("id", "title")
        for index in (True, 1.2, -1):
            with self.subTest(index=index), self.assertRaises(ValueError):
                RecordIssue("bad_record", index)
        with self.assertRaises(TypeError):
            Document(candidate, Availability.FULLTEXT, segments="not segments")
        with self.assertRaises(TypeError):
            Document(candidate, Availability.FULLTEXT, segments=("not a segment",))
        with self.assertRaises(TypeError):
            FieldEvidence(spans=("not a span",))
        with self.assertRaises(TypeError):
            PaperExtraction(method="not evidence")
        with self.assertRaises((TypeError, ValueError)):
            IdentityDecision(IdentityState.NEW, keys=(1,))
        with self.assertRaises(TypeError):
            ItemOutcome("id", ItemState.ADDED, identity="not a decision")
        with self.assertRaises(ValueError):
            CanonicalSegment("bad locator!", "text")

    def test_summary_counts_and_bounds_are_validated(self):
        args = ("run", RunState.RUNNING, AcquisitionMode.REPLAY, "deterministic", "2026-11-28T00:00:00Z")
        RunSummary(*args, counts=(("seen", 2),), bounds=(("max_items", 3),))
        for counts in ((("bad-key", 1),), (("seen", True),), (("seen", 1.0),), (("seen", 1), ("seen", 2)), (("x" * 65, 1),)):
            with self.subTest(counts=counts), self.assertRaises((TypeError, ValueError)):
                RunSummary(*args, counts=counts)
        for bounds in ((("max_items", 0),), (("timeout", float("inf")),), (("bad-key", 1),), (("timeout", "10"),), (("x", 1), ("x", 2))):
            with self.subTest(bounds=bounds), self.assertRaises((TypeError, ValueError)):
                RunSummary(*args, bounds=bounds)

    def test_env_ignore_semantics_in_temporary_git_repository(self):
        gitignore = Path(__file__).resolve().parents[2] / ".gitignore"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copyfile(gitignore, root / ".gitignore")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            for name, ignored in ((".env", True), (".env.local", True), (".env.example", False)):
                result = subprocess.run(["git", "check-ignore", "-q", name], cwd=root)
                self.assertEqual(result.returncode == 0, ignored, name)

    def test_run_config_has_explicit_modes_and_safe_positive_bounds(self):
        config = RunConfig(topic="NLP", query="retrieval augmented generation")
        self.assertEqual(config.acquisition_mode, AcquisitionMode.REPLAY)
        self.assertEqual(config.extraction_mode.value, "deterministic")
        self.assertGreater(config.max_items, 0)
        self.assertGreater(config.max_bytes, 0)
        self.assertGreater(config.max_pages, 0)
        self.assertGreater(config.max_text_chars, 0)
        self.assertGreater(config.timeout_seconds, 0)
        self.assertGreater(config.deadline_seconds, 0)
        with self.assertRaises(ValueError):
            RunConfig(topic="NLP", query=" ")
        with self.assertRaises(ValueError):
            RunConfig(topic="NLP", query="q", max_items=0)
        with self.assertRaises(ValueError):
            RunConfig(topic="NLP", query="q", max_items=1.5)
        with self.assertRaises(ValueError):
            RunConfig(topic="NLP", query="q", timeout_seconds=float("inf"))

    def test_supported_evidence_requires_a_nonempty_exact_span(self):
        with self.assertRaises(ValueError):
            FieldEvidence(state=EvidenceState.SUPPORTED)
        with self.assertRaises(ValueError):
            SourceSpan(
                document_digest="sha256:abc",
                source_id="paper-1",
                source_url="https://example.test/abstract",
                locator="abstract",
                start=0,
                end=0,
                quote="",
            )
        with self.assertRaises(ValueError):
            SourceSpan(
                document_digest="sha256:abc",
                source_id="paper-1",
                source_url="https://example.test/abstract",
                locator="abstract",
                start=0.5,
                end=2,
                quote="ab",
            )
        span = SourceSpan(
            document_digest="sha256:abc",
            source_id="paper-1",
            source_url="https://example.test/abstract",
            locator="abstract",
            start=2,
            end=5,
            quote="abc",
        )
        self.assertEqual(FieldEvidence(state=EvidenceState.SUPPORTED, spans=(span,)).spans, (span,))

    def test_enum_and_segment_values_are_validated_and_immutable(self):
        with self.assertRaises(ValueError):
            RunConfig(topic="NLP", query="q", acquisition_mode="surprise")
        candidate = Candidate(source_id="source:1", title="A paper")
        with self.assertRaises(ValueError):
            Document(candidate=candidate, availability="unknown")
        with self.assertRaises(ValueError):
            PaperExtraction(mode="unknown")
        with self.assertRaises(ValueError):
            FieldEvidence(state="unknown")
        with self.assertRaises(ValueError):
            IdentityDecision(state="unknown")
        with self.assertRaises(ValueError):
            ItemOutcome(record_id="source:1", state="unknown")
        with self.assertRaises(ValueError):
            RunSummary(
                run_id="run:1",
                state="unknown",
                acquisition_mode=AcquisitionMode.REPLAY,
                extraction_mode="deterministic",
                started_at="2026-11-28T00:00:00Z",
            )
        self.assertEqual(Availability.ABSTRACT_ONLY.value, "abstract_only")
        self.assertEqual(ItemState.PARTIAL.value, "partial")
        self.assertEqual(RunState.CANCELLED.value, "cancelled")
        with self.assertRaises(ValueError):
            CanonicalSegment(locator="abstract", text="")
        config = RunConfig(topic="NLP", query="q")
        with self.assertRaises(FrozenInstanceError):
            config.topic = "changed"

    def test_extraction_exposes_the_five_named_fields(self):
        extraction = PaperExtraction()
        self.assertEqual(
            tuple(name for name in ("research_question", "method", "data", "results", "limitations")
                  if hasattr(extraction, name)),
            ("research_question", "method", "data", "results", "limitations"),
        )
        self.assertTrue(all(getattr(extraction, name).state is EvidenceState.MISSING for name in (
            "research_question", "method", "data", "results", "limitations"
        )))


if __name__ == "__main__":
    unittest.main()
