"""Generate a strictly sanitized static snapshot for the PaperTrail web UI."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_FRAGMENTS = (
    "Downloads",
    "永恆戰神",
    "agentware-trap-pack",
    "EXPECTED.md",
    "manifest.json",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _assert_no_leaks(payload_text: str, repo_root: Path) -> None:
    for fragment in FORBIDDEN_FRAGMENTS:
        if fragment in payload_text:
            raise ValueError(f"forbidden_fragment_detected:{fragment}")
    fixture_path = repo_root / "fixtures" / "demo" / "replay.json"
    if fixture_path.is_file():
        fixture = _load_json(fixture_path)
        for record in fixture.get("records", []):
            for segment in record.get("segments", []):
                for line in segment.get("text", "").splitlines():
                    if line.strip() and line in payload_text:
                        raise ValueError("raw_fixture_segment_leak")
            abstract = record.get("candidate", {}).get("abstract")
            if abstract and abstract in payload_text:
                raise ValueError("raw_fixture_abstract_leak")


def build_web_snapshot(repo_root: Path = REPO_ROOT) -> dict:
    g1_raw = _load_json(repo_root / "evidence" / "g1-replay.json")
    g2_raw = _load_json(repo_root / "evidence" / "live-metadata.json")
    trap_raw = _load_json(repo_root / "evidence" / "trap-pack-research-study.json")

    paper = g1_raw["paper_evidence"]
    sanitized_paper = {
        "title": paper["title"],
        "doi": paper["doi"],
        "source_url": paper["source_url"],
        "redistribution_license": paper["redistribution_license"],
        "rights_evidence_status": paper["rights_evidence_status"],
        "rights_evidence_path": paper["rights_evidence_path"],
        "rights_scope": paper["rights_scope"],
        "attribution_and_changes_documented": paper["attribution_and_changes_documented"],
        "verbatim_excerpt_word_count": paper["verbatim_excerpt_word_count"],
        "supported_fields": list(paper["supported_fields"]),
        "missing_fields": ["data", "results", "limitations"],
        "coverage": paper["coverage"],
        "independent_scientific_validation": paper["independent_scientific_validation"],
    }

    snapshot = {
        "schema_version": 1,
        "generated_at_utc": _utc_now(),
        "project": {
            "name": "PaperTrail",
            "track": "Research & Study",
            "license": "MIT (original code only)",
            "default_acquisition": "replay",
            "default_extraction": "deterministic",
            "dependencies": "Python >=3.11 standard library only",
        },
        "gates": {
            "g1": {
                "status": g1_raw["status"],
                "verified_at_utc": g1_raw["verified_at_utc"],
                "base_commit": g1_raw["base_commit"],
                "validated_worktree_snapshot_sha256": g1_raw["validated_worktree_snapshot_sha256"],
                "source_fixture_sha256": g1_raw["source_fixture_sha256"],
                "validation_runs": g1_raw["validation_runs"],
                "replay": g1_raw["replay"],
                "paper_evidence": sanitized_paper,
                "limitations": g1_raw["limitations"],
            },
            "g2": {
                "g2_status": g2_raw["g2_status"],
                "timestamp_utc": g2_raw["timestamp_utc"],
                "endpoint": g2_raw["endpoint"],
                "query": g2_raw["query"],
                "http_status": g2_raw["http_status"],
                "request_count": g2_raw["request_count"],
                "byte_count": g2_raw["byte_count"],
                "result_count": g2_raw["result_count"],
                "candidate_count": g2_raw["candidate_count"],
                "rejection_count": g2_raw["rejection_count"],
                "truncated": g2_raw["truncated"],
                "digest": g2_raw["digest"],
                "bounds": g2_raw["bounds"],
                "provenance": g2_raw["provenance"],
            },
            "g3": {
                "status": "mocked_boundary_verified",
                "focused_tests": 20,
                "real_provider_tested": False,
                "default_mode": "deterministic",
                "fallback_codes": [
                    "adapter_unavailable",
                    "adapter_timeout",
                    "adapter_error",
                    "adapter_invalid_proposal",
                ],
            },
            "g4": {
                "status": "controlled_local_verified",
                "acknowledgment_seconds": 0.0057,
                "terminal_exit_seconds": 0.0581,
                "latest_observed_ack_seconds": 0.0053,
                "latest_observed_exit_seconds": 0.0549,
                "note": "Controlled local worker measurement only; not a network/OS guarantee.",
            },
        },
        "trap_pack": trap_raw,
        "sample_replay_runs": [
            {
                "run_id": "sample_replay_run_1",
                "label": "Run 1 (Initial Offline Replay)",
                "state": "partial",
                "acquisition_mode": "replay",
                "extraction_mode": "deterministic",
                "canonical_versions_total": 1,
                "counts": {"partial": 2, "needs_review": 1, "failed": 1},
                "outcomes": [
                    {
                        "record_id": "item_0",
                        "state": "partial",
                        "reason_code": "partial_coverage",
                        "identity_state": "new",
                        "identity_reason_code": "new_identity",
                    },
                    {
                        "record_id": "item_1",
                        "state": "needs_review",
                        "reason_code": "identity_review",
                        "identity_state": "ambiguous",
                        "identity_reason_code": "title_suggestion",
                    },
                    {
                        "record_id": "item_2",
                        "state": "partial",
                        "reason_code": "document_unavailable",
                        "identity_state": "new",
                        "identity_reason_code": "new_identity",
                    },
                    {
                        "record_id": "rejected_3",
                        "state": "failed",
                        "reason_code": "record_rejected",
                        "identity_state": None,
                        "identity_reason_code": None,
                    },
                ],
                "events": [
                    {"sequence": 1, "code": "run_started", "metrics": {}},
                    {"sequence": 2, "code": "item_committed", "metrics": {"failed": 1}},
                    {
                        "sequence": 3,
                        "code": "item_committed",
                        "metrics": {"partial": 1, "used_model": False, "used_fallback": False},
                    },
                    {"sequence": 4, "code": "item_committed", "metrics": {"needs_review": 1}},
                    {"sequence": 5, "code": "item_committed", "metrics": {"partial": 1}},
                    {"sequence": 6, "code": "run_partial", "metrics": {"items": 4}},
                ],
            },
            {
                "run_id": "sample_replay_run_2",
                "label": "Run 2 (Repeat Offline Replay)",
                "state": "partial",
                "acquisition_mode": "replay",
                "extraction_mode": "deterministic",
                "canonical_versions_total": 1,
                "counts": {"duplicate": 1, "partial": 1, "needs_review": 1, "failed": 1},
                "outcomes": [
                    {
                        "record_id": "item_0",
                        "state": "duplicate",
                        "reason_code": "duplicate",
                        "identity_state": "duplicate",
                        "identity_reason_code": "known_version",
                    },
                    {
                        "record_id": "item_1",
                        "state": "needs_review",
                        "reason_code": "identity_review",
                        "identity_state": "ambiguous",
                        "identity_reason_code": "title_suggestion",
                    },
                    {
                        "record_id": "item_2",
                        "state": "partial",
                        "reason_code": "document_unavailable",
                        "identity_state": "new",
                        "identity_reason_code": "new_identity",
                    },
                    {
                        "record_id": "rejected_3",
                        "state": "failed",
                        "reason_code": "record_rejected",
                        "identity_state": None,
                        "identity_reason_code": None,
                    },
                ],
                "events": [
                    {"sequence": 1, "code": "run_started", "metrics": {}},
                    {"sequence": 2, "code": "item_committed", "metrics": {"failed": 1}},
                    {"sequence": 3, "code": "item_committed", "metrics": {"duplicate": 1}},
                    {"sequence": 4, "code": "item_committed", "metrics": {"needs_review": 1}},
                    {"sequence": 5, "code": "item_committed", "metrics": {"partial": 1}},
                    {"sequence": 6, "code": "run_partial", "metrics": {"items": 4}},
                ],
            },
        ],
    }

    rendered = json.dumps(snapshot, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
    _assert_no_leaks(rendered, repo_root)
    return snapshot


def write_web_snapshot(repo_root: Path = REPO_ROOT, output_path: Path | None = None) -> Path:
    snapshot = build_web_snapshot(repo_root)
    rendered = json.dumps(snapshot, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
    _assert_no_leaks(rendered, repo_root)
    target = (output_path or (repo_root / "web" / "data" / "snapshot.json")).absolute()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name("." + uuid4().hex + ".tmp")
    try:
        with tmp.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(rendered)
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink()
    return target


if __name__ == "__main__":
    written = write_web_snapshot()
    print(json.dumps({"snapshot_written": written.relative_to(REPO_ROOT).as_posix()}))
