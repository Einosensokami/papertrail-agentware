# Independent Fresh-Machine Verification Log (Historical Snapshot — 2026-11-28)

> **Scope note:** This log was recorded by teammate `@Genyi123` on an independent fresh machine against an early 2026-11-28 snapshot (`114` tests). The HTTP 200 / `var/live-check` checks below correspond to the bounded live arXiv metadata check (G2) rather than the credential-free offline replay gate (G1).
>
> For the latest official **164-test** verification, cross-interpreter G1 offline replay, 5-abstract quality baseline, autonomy companion proof, and isolated 4/20 Trap Pack results, see [`README.md`](../README.md), [`docs/DEMO.md`](DEMO.md), [`docs/QUALITY_EVALUATION.md`](QUALITY_EVALUATION.md), and [`evidence/`](../evidence/).

---

Release Acceptance (G1)
Verification Results
Automated Tests
PASS

Evidence:

Ran 114 tests
Result: OK
Fresh Environment Setup
PASS

Evidence:

Installed Git
Installed Python 3.15.2
Cloned repository
Executed workflow successfully
End-to-End Workflow
PASS

Evidence:

Command executed successfully
HTTP 200 received
Status metadata_ok
Evidence Provenance
PASS

Evidence:

SHA256 digest generated
Timestamp recorded
Provenance recorded
Reading List
PASS

Evidence:

var/live-check/reading-list.md
Brief Generation
PASS

Evidence:

var/live-check/runs/dad2041abf35428196f612757a03147a/brief.md
var/live-check/runs/84691555691d41b3bc600ffe8f9aa1f9/brief.md
Deduplication
PASS

Evidence:

Second execution returned:

duplicate = 3

Re-run Idempotency
PASS

Evidence:

Existing records detected
Duplicate count = 3
No duplicate insertions created
Run Traceability
PASS

Evidence:

Unique run_id generated on each execution
Historical run artifacts retained
Run IDs:

dad2041abf35428196f612757a03147a
84691555691d41b3bc600ffe8f9aa1f9
Result
G1 release acceptance validated locally.

Status: PASS
