"""Score a private five-abstract capture against a frozen, agent-reviewed rubric.

No network, model calls, external packages, or official Trap Pack files are used.
Published JSON contains counts, hashes, and review reasons, not abstract text.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from papertrail.contracts import CancelToken, EvidenceState, FieldEvidence, PaperExtraction, RunConfig, SourceSpan
from papertrail.documents.evidence import EvidenceValidator, FIELDS
from papertrail.documents.extract import DeterministicExtractor
from papertrail.documents.ingest import LocalUploadAcquisition


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(rows):
    values = [field for row in rows for field in row["fields"].values()]
    emitted = sum(v["predicted_supported"] for v in values)
    expected = sum(v["expected_present"] for v in values)
    correct_supported = sum(v["verdict"] == "correct" for v in values)
    correct_missing = sum(v["verdict"] == "correct_missing" for v in values)
    return {
        "papers": len(rows), "field_decisions": len(values),
        "expected_present": expected, "expected_absent": len(values) - expected,
        "emitted_supported": emitted,
        "correct_supported": correct_supported, "correct_missing": correct_missing,
        "missed_present_fields": sum(v["verdict"] == "missed" for v in values),
        "incorrect_or_insufficient_supported": emitted - correct_supported,
        "semantic_precision": correct_supported / emitted if emitted else None,
        "semantic_recall": correct_supported / expected if expected else None,
        "field_decision_agreement": (correct_supported + correct_missing) / len(values),
        "exact_valid_spans": sum(row["exact_valid_spans"] for row in rows),
        "total_spans": sum(row["total_spans"] for row in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-dir", required=True)
    parser.add_argument("--corpus-dir", default="var/quality-eval")
    parser.add_argument("--review", default="fixtures/quality/baseline-review.json")
    parser.add_argument("--output", default="evidence/quality-baseline.json")
    args = parser.parse_args()
    corpus_dir = (ROOT / args.corpus_dir).resolve()
    capture = (ROOT / args.capture_dir).resolve()
    review_path = (ROOT / args.review).resolve()
    output = (ROOT / args.output).resolve()
    if not corpus_dir.is_relative_to(ROOT / "var") or not capture.is_relative_to(ROOT / "var"):
        parser.error("private inputs must remain under var/")
    if not review_path.is_relative_to(ROOT) or not output.is_relative_to(ROOT):
        parser.error("review and output must remain in this repository")
    reference_path = ROOT / "fixtures/quality/reference.json"
    corpus_path = corpus_dir / "corpus.json"
    library_path = capture / "library-private.json"
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    review = json.loads(review_path.read_text(encoding="utf-8"))
    autonomy = json.loads((capture / "autonomy.json").read_text(encoding="utf-8"))
    sources = json.loads((corpus_dir / "sources.json").read_text(encoding="utf-8"))
    corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
    library = json.loads(library_path.read_text(encoding="utf-8"))
    ref_hash = digest(reference_path)
    if review["reference_sha256"] != ref_hash or autonomy["reference_sha256_before_run"] != ref_hash:
        raise ValueError("reference_changed_since_capture")
    if digest(corpus_path) != autonomy["corpus_sha256"]:
        raise ValueError("corpus_changed_since_capture")
    if review["run_id"] != autonomy["first"]["summary"]["run_id"]:
        raise ValueError("review_run_mismatch")
    refs = {r["source_id"]: r for r in reference["papers"]}
    actual = {p["source_id"]: p for p in library}
    ids = {p["source_id"] for p in corpus}
    if len(ids) != 5 or set(refs) != ids or set(actual) != ids or len(library) != 5:
        raise ValueError("corpus_reference_capture_mismatch")
    cfg = RunConfig("Natural abstract quality evaluation", "fixed ACL sample", max_items=5)
    acquisition = LocalUploadAcquisition([("corpus.json", json.dumps(corpus, ensure_ascii=False))])
    token = CancelToken()
    batch = acquisition.discover(cfg, token)
    if batch.issues or len(batch.candidates) != 5:
        raise ValueError("corpus_ingestion_failed")
    results = {"deterministic": [], "model_assisted": []}
    private_baseline = []
    for candidate in batch.candidates:
        document = acquisition.fetch(candidate, cfg, token)
        baseline = DeterministicExtractor().extract(document, token)
        private_baseline.append({"source_id": candidate.source_id, "extraction": asdict(baseline)})
        paper = actual[candidate.source_id]
        fields = {}
        for name in FIELDS:
            field = paper["fields"][name]
            spans = tuple(SourceSpan(
                s["document_digest"], candidate.source_id, candidate.source_url,
                s["locator"], s["start"], s["end"], s["quote"],
            ) for s in field["spans"])
            fields[name] = FieldEvidence(EvidenceState(field["state"]), spans, field.get("reason"))
        model = PaperExtraction(**fields)
        expected_present = set(refs[candidate.source_id]["expected_present"])
        expected_reviews = review["supported_fields"][candidate.source_id]
        supported_names = {name for name in FIELDS if getattr(model, name).state is EvidenceState.SUPPORTED}
        if set(expected_reviews) != supported_names:
            raise ValueError("semantic_review_does_not_cover_exactly_supported_fields")
        for mode, extraction in (("deterministic", baseline), ("model_assisted", model)):
            issues = EvidenceValidator().validate(document, extraction)
            if issues:
                raise ValueError("captured_evidence_failed_independent_validation")
            total_spans = sum(len(getattr(extraction, name).spans) for name in FIELDS)
            decisions = {}
            for name in FIELDS:
                emitted = getattr(extraction, name).state is EvidenceState.SUPPORTED
                if emitted:
                    if mode == "deterministic":
                        raise ValueError("deterministic_output_requires_semantic_review")
                    judgment = expected_reviews[name]
                    if judgment["verdict"] not in ("correct", "wrong_field", "insufficient_specificity"):
                        raise ValueError("invalid_semantic_verdict")
                    if judgment["verdict"] == "correct" and name not in expected_present:
                        raise ValueError("correct_support_conflicts_with_reference")
                    verdict, reason = judgment["verdict"], judgment["reason"]
                else:
                    verdict = "missed" if name in expected_present else "correct_missing"
                    reason = refs[candidate.source_id]["criteria"][name]
                decisions[name] = {
                    "expected_present": name in expected_present,
                    "predicted_supported": emitted, "verdict": verdict, "reason": reason,
                }
            results[mode].append({
                "source_id": candidate.source_id, "name": refs[candidate.source_id]["name"],
                "document_digest": document.digest, "fields": decisions,
                "exact_valid_spans": total_spans, "total_spans": total_spans,
                "run_id": paper["run_id"] if mode == "model_assisted" else None,
                "fallback_reason": paper["fallback_reason"] if mode == "model_assisted" else None,
            })
    (capture / "deterministic-private.json").write_text(json.dumps(private_baseline, indent=2) + "\n", encoding="utf-8")
    report = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "reviewer": reference["reviewer"], "scope": reference["scope"],
        "protocol": reference["protocol"],
        "reference_sha256": ref_hash, "review_sha256": digest(review_path),
        "corpus_sha256": digest(corpus_path), "private_capture_sha256": digest(library_path),
        "model": autonomy["model"], "sources": sources["papers"],
        "summary": {mode: summarize(rows) for mode, rows in results.items()},
        "details": results,
        "limitations": [
            "Agent-authored criteria and agent semantic judgments; independent human review remains pending.",
            "Five selected English abstracts from one publisher, one model run, no repeated-run confidence estimates.",
            "No abstract explicitly states a study limitation under this rubric, so limitations recall cannot be measured.",
            "Exact-span validity is measured separately from semantic classification; neither establishes scientific truth.",
            "This measures extraction quality, not measured researcher time savings or full-paper comprehension.",
            "The deterministic baseline is intentionally label-based and is not a general natural-prose extractor.",
            "No provider receipts retained; use capture provenance rather than mode labels alone to assess model usage.",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"]))


if __name__ == "__main__":
    main()
