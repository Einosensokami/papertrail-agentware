# Offline demo runbook - recording pending

No video has been recorded in this task. Target duration: 2 minutes 55 seconds
(maximum 3 minutes). Recording and form submission remain pending.
This is a proposed recording sequence, not an execution or acceptance record.
Fresh isolated G1 validation passed on Windows Python 3.11.9 and 3.14.3 and WSL Linux Python 3.13.12. The
sanitized metrics are in evidence/g1-replay.json; recording remains pending.

Before recording, confirm the fresh G1 result and tested tree, use an existing
Python with sqlite3, and show only sanitized summaries and documentation.
No installs, credentials, provider/model calls, live discovery, or public writes
are needed. Use a new operator-chosen state directory inside ignored var/;
do not delete or overwrite existing state. Do not open the raw fixture or quoted
reading outputs on screen. Cite the provenance and sanitized structural metrics
instead; no abstract text should appear in recording, logs, or public evidence.

From the repository root in PowerShell:

    $env:PYTHONPATH = "src"
    python -m papertrail --help
    python -m papertrail run --mode replay --config config/topic.toml --state-dir var/demo-recording

The last command triggers the unattended workflow. The excerpt/synthetic fixture
normally exits 2 with truthful partial coverage; this is not complete item
success. Capture the generated run ID and paths from its JSON summary. Repeat
the same command using the same state directory to demonstrate duplicate handling.
Use a new unused directory if var/demo-recording already holds unrelated work.

    python -m papertrail status --run-id <actual-run-id> --state-dir var/demo-recording
    python -m papertrail stop --run-id <active-run-id> --state-dir var/demo-recording

Substitute actual IDs; angle-bracket values are placeholders. A normal replay
may finish too quickly for an interactive stop. Report the historical controlled
G4 measurement, or separately record an authorized controlled local-worker test;
do not pretend stopping an already terminal replay demonstrates active cancellation.

| Time | Recording content |
| --- | --- |
| 0:00-0:20 | Topic, replay label, deterministic mode, no credentials/install, exact tested interpreters (Windows Python 3.11.9/3.14.3 and WSL Linux Python 3.13.12). Fresh isolated G1 setup met the 15-minute target on all three tested interpreters; exact timings are in the sanitized evidence file. Do not present them as a new measurement from the recording. |
| 0:20-0:35 | Show the historical G2 sanitized HTTP 200/three-candidate record, dated 2026-11-28. State that no live request is being made in this demonstration. |
| 0:35-1:35 | Trigger once, wait unattended for JSON terminal partial status and generated output paths. Explain validated spans/locators, absent fields, and visible failed/needs-review outcomes without opening source text. |
| 1:35-2:05 | Repeat in the same state directory; show the duplicate outcome. Fresh isolated G1 verified the canonical version count stayed 1 to 1. |
| 2:05-2:30 | Show stop command usage and historical controlled G4 timings (0.0057 s acknowledgment, 0.0581 s terminal/process exit), with limitations. No claim of a newly filmed active stop. |
| 2:30-2:55 | Show sanitized test counts and G1 pass for offline replay, the mocked G3 limitation, the 4-of-20 isolated Research & Study Trap Pack guardrail summary (`docs/TRAP_PACK_RESULTS.md`, no gold comparison), and CC BY 4.0 excerpt attribution/MIT scope. |

The requested run reaches a truthful terminal state and persists committed reading
outputs; it does not imply every item succeeded. Quoted reading-list/brief content
remains private under var/. Do not manufacture a trace viewer, audit-export
command, live progress UI, or recorded artifact that the current CLI does not have.
