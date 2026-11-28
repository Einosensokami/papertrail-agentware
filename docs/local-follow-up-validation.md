# Local follow-up validation — 2026-11-28

Environment: Windows RTX4050 checkout. The controller used the explicitly selected Windows interpreters and captured only test counts, exit codes, and test IDs; no raw fixture text was emitted.

## Offline tests

| Interpreter | Focused G3 tests | Synthetic safety | Full suite | Result |
| --- | ---: | ---: | ---: | --- |
| Python 3.14.2 | 20 passed | 1 passed | 135 run, 0 failures/errors/skips | exit 0 |
| Python 3.11.9 | 20 passed | 1 passed | 135 run, 0 failures/errors/skips | exit 0 |

Commands run on both interpreters:

- `python -B -m unittest tests.documents.test_model_adapter tests.integration.test_extraction_modes -v`
- `python -B -m unittest tests.integration.test_synthetic_safety -v`
- `python -B -m unittest discover -s tests -v`

An earlier agent/sandbox execution reported a Git-dependent environment error in `test_env_ignore_semantics_in_temporary_git_repository` and four platform-dependent skips (130 passed, 1 error, 4 skipped). Those sandbox-specific results are preserved as historical; the controller's later exact Windows runs above completed with exit 0 and no skips on both installed interpreters.

## Rights evidence and G1 acceptance

The article-page license footer was captured on 2026-11-28, limited to copyright/license text and links; the retained record is `evidence/acl-license-footer.md`. The documented authored abstract excerpts are covered by the CC BY 4.0 statement on the 2024 ACL Anthology article page, subject to third-party exclusions and attribution/change requirements. No abstract text is included in the capture.

Fresh isolated, pip-free G1 validation passed on Windows/Python 3.11.9 and 3.14.2; clean setup was under 15 minutes on both. Both full suites ran 135 tests with zero skips. In both replays, two terminal runs were labeled `partial`, outcome counts matched expectations, citations/locators and ordered traces were verified, and canonical version counts remained 1 → 1 with a visible duplicate on repeat. Exact setup timings are recorded in `evidence/g1-replay.json`; overall G1 passes only for this credential-free offline replay scope.

During validation, no application network request, provider/model call, official harness, official input inspection, or recording occurred. This validation report does not record any later repository publication. The official harness remains not run; the demo recording is pending.

## Protected files and repository checks

The fixture, existing CLI integration test, deterministic extractor, and schema-v1 contract remain byte-identical to the task-start hashes. `git diff --check` and Git status were executed by the controller and succeeded. The worktree remains local, unstaged, and uncommitted.
