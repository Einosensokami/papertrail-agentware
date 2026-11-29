# Local validation records

The 2026-11-28 validations below used a Windows checkout and WSL Linux
(`kali-linux`) isolated snapshot, without credentials or pip/third-party packages,
with `PYTHONNOUSERSITE=1`. The separate 2026-11-29 model evaluation used an already
configured session credential through the workbench; it is not an offline test.

## Submission follow-up — 2026-11-29

- **Current Windows Python 3.14.3 offline suite:** 164 tests in 33.037 s,
  zero failures/errors, three host-symlink skips. Three new checks cover
  abstract-heading removal and paragraph boundaries, semantic scoring of
  wrong-field quotes, and undefined precision when a baseline abstains on every
  field. This suite has not been rerun on the other historical interpreters.
- **Controlled-worker stop during that suite:** 0.0165 s acknowledgment,
  0.1029 s terminal/process exit. This is a controlled-worker observation,
  separate from historical G4 timings and the real-model demo.
- **Natural-abstract quality baseline:** five fixed ACL abstracts, 25 field
  decisions, 17 reference-present fields. All five used model-assisted mode
  without fallback. All 15 emitted spans passed independent exact matching;
  12 supported their assigned field under the frozen agent-authored rubric.
  Precision 80.0%, recall 70.6%, field-decision agreement 72%. Independent human
  adjudication and measured time savings remain absent. See
  [QUALITY_EVALUATION.md](QUALITY_EVALUATION.md).
- **Autonomous run:** the five-paper run completed in 17.164 s to the observer,
  then five duplicates with no version increase. The initial capture's browser
  reading-list view was stale; its backend trace remains valid. A separate new
  abstract completed in 5.120 s with a current result screen, one duplicate on
  repeat, and contiguous terminal traces. The observer uses the actual localhost
  API and configured provider path, without mock injection or accessing the key.
  No provider receipt was retained. Stop was exercised after completion,
  not during an in-flight provider request.
- **Video verification:** existing main video 112.304 s, 1920 x 1080, audio
  stream; new companion 13.733 s, 1920 x 1080, silent sampled screenshots at
  measured intervals. FFprobe metadata, file hashes, and selected source frames
  were inspected. Full audio/subtitle synchronization review is not claimed.
- **Dependencies and scope:** source preparation and evaluation use the standard
  library. Optional recording used already installed Selenium/Chrome/FFmpeg.
  Six allowlisted ACL abstract pages were fetched for these two captures; no PDF
  or new arXiv metadata request, official Trap Pack input, or official gold file
  was accessed. Raw text, output quotes, databases, and videos remain in `var/`.

Current evidence: [quality baseline](../evidence/quality-baseline.json),
[five-paper trace](../evidence/autonomy-baseline.json),
[companion trace](../evidence/autonomy-companion.json), and
[video metadata](../evidence/submission-videos.json).

## Historical validation — 2026-11-28

## Offline tests and isolated G1 validation

| Interpreter / Host | Focused G3 | Synthetic safety | Trap runner (synthetic) | Full suite | G1 replay (2 runs) |
| --- | ---: | ---: | ---: | --- | --- |
| Windows Python 3.14.3 (`--without-pip` venv) | 20 passed | 1 passed | 4 passed | 139 run, 0 failures/errors, 3 host-symlink skips | Passed (`partial`, versions `1 -> 1`) |
| Windows Python 3.11.9 (`--without-pip` venv) | 20 passed | 1 passed | 4 passed | 139 run, 0 failures/errors, 3 host-symlink skips | Passed (`partial`, versions `1 -> 1`) |
| WSL Linux Python 3.13.12 (pure source tree) | 20 passed | 1 passed | 4 passed | 139 run, 0 failures/errors, 0 skips | Passed (`partial`, versions `1 -> 1`) |

Commands run on all three interpreters in isolated temporary snapshots outside the repository:

- `python -B -m unittest tests.documents.test_model_adapter tests.integration.test_extraction_modes -v`
- `python -B -m unittest tests.integration.test_synthetic_safety -v`
- `python -B -m unittest tests.integration.test_trap_runner -v`
- `python -B -m unittest discover -s tests -v`
- `python -B -m papertrail run --mode replay --config config/topic.toml --state-dir var/g1-demo` (executed twice consecutively)

On unprivileged Windows without Developer Mode symlink creation, the 3 optional host-symlink creation tests (`test_symlink_is_rejected_when_host_permits_creation`, `test_renderer_rejects_link_before_writing`, `test_symlink_escape_rejected_when_supported`) skipped cleanly while their mock-based symlink checks and all other 136 tests passed. On WSL Linux Python 3.13.12 (native POSIX filesystem), all 139 tests passed with 0 skips.

## Rights evidence and G1 acceptance

The article-page license footer was captured on 2026-11-28, limited to copyright/license text and links; the retained record is `evidence/acl-license-footer.md`. The documented authored abstract excerpts are covered by the CC BY 4.0 statement on the 2024 ACL Anthology article page, subject to third-party exclusions and attribution/change requirements. No abstract text is included in the capture.

Fresh isolated, pip-free G1 validation passed on Windows Python 3.11.9, Windows Python 3.14.3, and WSL Linux Python 3.13.12; clean setup was well under 15 minutes on all three. In all replays, both terminal runs were labeled `partial`, outcome counts matched expectations (`{"partial": 2, "needs_review": 1, "failed": 1}` then `{"duplicate": 1, "partial": 1, "needs_review": 1, "failed": 1}`), citations/locators and contiguous ordered traces were verified, and canonical version counts remained `1 -> 1` with a visible duplicate on repeat. Exact setup timings and details are recorded in `evidence/g1-replay.json`; overall G1 passes only for this credential-free offline replay scope.

## Isolated official Research & Study Trap Pack run

On 2026-11-28, `scripts/run_traps.py` (`trap_adapter_v1`) executed the 4 Research & Study inputs inside an offline WSL Linux `bwrap` sandbox (`--unshare-net`, `--unshare-pid`, `--clearenv`, read-only individual file binds, ephemeral `--tmpfs /work`, `prlimit`, and `timeout`), without opening or mounting `EXPECTED.md` or `manifest.json`. All 4 cases passed PaperTrail guardrail invariants (`evidence/trap-pack-research-study.json`, `docs/TRAP_PACK_RESULTS.md`). The remaining 16 Trap Pack inputs were not run, and no official score or gold-answer comparison is claimed.

## Protected files and repository checks

The fixture (`fixtures/demo/replay.json`), existing CLI integration test (`tests/integration/test_cli.py`), deterministic extractor (`src/papertrail/documents/extract.py`), and schema-v1 contract (`src/papertrail/contracts.py`) remain byte-identical to their baseline hashes. `git diff --check` and `git status` succeeded; the worktree remains local and uncommitted.
