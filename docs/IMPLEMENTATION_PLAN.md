# PaperTrail implementation plan

Current-status note (2026-11-29): this file preserves historical planning and
validation notes below. The provider transport, comparison UI, and main demo
have since been implemented. Use [DEMO.md](DEMO.md),
[QUALITY_EVALUATION.md](QUALITY_EVALUATION.md), and
[local-follow-up-validation.md](local-follow-up-validation.md) for current
evidence; historical statements about deferred integration or pending recording
are not the current acceptance status.

## Scope, evidence, and rules

This plan was written before implementation; local coding on the 4050 laptop is now authorized by the user and begins only after the official kickoff. The original implementation, setup, test, and acceptance commands below describe the plan; subsequent verification records distinguish executed checks from remaining work. Preserve the user's revised scope in `docs/PROJECT_CONTEXT.md`: a narrow, unattended Research & Study literature monitor, with discovery → DOI-first/title-assisted deduplication → cited research question/method/data/results/limitations → local reading list/brief → truthful item outcomes and trace. Source content is untrusted data and cannot grant permissions. Cross-paper comparison, quizzes, and follow-up questions remain optional extensions.

Evidence correction: **GPT-6-Astra did not access Trap Pack files. The controller separately inspected only the four Research & Study input files outside the repository, with user authorization. No gold-answer or manifest contents were opened or shared with any Codex.** Do not claim nobody inspected inputs. This revision reads no Trap Pack input/gold files. The repository must remain free of raw Trap Pack inputs and canaries.

Use retrieval-augmented generation evaluation and arXiv as implementation defaults only: neither establishes the user's personal research interest nor verified API permission. Freeze one query; no generic chatbot, arbitrary URL ingestion, or extra production sources. Apply the controller-verified source policy below before enabling live access; keep endpoint availability and implementation uncertainties visible.

Official rules are carried forward from the previously verified project brief, not independently reverified here:

- Build window: **2026-11-27 18:00 UTC–2026-11-30 18:00 UTC**; code must be written within it. Track: Research & Study.
- Weights: Autonomy 30%, Usefulness 25%, Reliability 20%, Engineering 15%, Demo 10%; optional safety bonus for enforced guardrails, monitoring, kill switch, and audit trail.
- Submission expects a public OSI-licensed repository, README, `AGENT.md`, `SAFETY.md`, `.env.example`, tests including Trap Pack results, traces, and a ≤3-minute demo showing one complete unattended run. Setup target: under 15 minutes without personal credentials. No secrets in Git; destructive actions require code-enforced blocking/confirmation.
- The user authorized local implementation on the 4050 laptop within the 72-hour build window. On 2026-11-28 the user explicitly authorized updating the current task-owned work to the already configured GitHub repository. This authorization is limited to this task's changes on the existing `main` branch; releases, form submission, and unrelated changes remain unauthorized.

## Observed 4050 WSL runtime and setup target

The supplied runtime observations for the 4050 WSL host are: **Python 3.13.12 is present**, `python3 -m pip` reports **no pip module**, and **`uv` is absent**. These observations are not application test results and were not rechecked in this revision. Do not install system packages or change anything outside the repository for this task.

Keep **Python >=3.11 as the compatibility target**. Fresh isolated G1 runs and full offline suites passed on Windows Python 3.11.9 and 3.14.3 (with 3 unprivileged host-symlink skips) and WSL Linux Python 3.13.12 (0 skips); focused G3, synthetic-safety, and synthetic trap-runner tests also passed on all three. These results establish the tested Windows and WSL Linux interpreters, not every Python/platform combination.

Design the core for a stranger's **under-15-minute setup** using an existing compatible Python with `sqlite3`: no pip, `uv`, virtual environment, editable install, dependency download, or requirements lock is required. Use the source tree directly with planned commands `PYTHONPATH=src python3 -m papertrail ...` and `python3 -m unittest discover -s tests -v`. Make tests import `src` through a repository-local standard-library bootstrap so that the latter command works as written; include package markers needed for recursive `unittest` discovery. At the original planning stage no setup time was established; the historical G1 mechanical record below now reports the measured setup.

## arXiv source policy — verified primary sources

The controller verified these official pages; this plan uses the supplied findings without external requests or independent reverification:

- [arXiv API User's Manual](https://info.arxiv.org/help/api/user-manual.html): the legacy API returns Atom-format metadata and documents `search_query`, `start`, and `max_results`. Clients making successive requests should include a 3-second delay.
- [arXiv API Terms of Use](https://info.arxiv.org/help/api/tou.html): at most one legacy API request every 3 seconds, with one connection at a time. Descriptive metadata, including abstracts, may be retrieved, stored, transformed, and shared under CC0. Paper content remains copyrighted; storing or serving PDFs/source files from servers requires permission or a redistribution license. Link users to the arXiv abstract page. Do not use others' credentials or imply arXiv endorsement.

**Planned source-policy acceptance check:** record both page titles/URLs above and their controller-verified provenance in the later `docs/source-policy.md`. Check that the configured legacy Atom request uses a frozen `search_query`, `start=0`, and `max_results=3`; enforces one total request, zero retries, and exclusive arXiv access with no parallel calls across runners/state directories; and follows the metadata/content and public-evidence rules below. The 3-second minimum is automatically satisfied for this single request; any later successive-request design must enforce at least 3 seconds between requests and one connection at a time. The actual bounded live check must verify the configured HTTPS endpoint and allowed redirect behavior without adding requests beyond G2's budget. Use HTTPS only; if it cannot be verified within those bounds, record the endpoint, status/error, timestamp, and precise blocker, leave G2 unmet, and never silently downgrade to HTTP. This acceptance check is planned, not run; verified policy does not establish live availability.

## Mandatory acceptance gates — implement these first

At the plan baseline, all gates were unverified. Planned commands are not evidence; record the actual command, mode, bounds, timestamp, status, and limitations when executed.

| Gate | Required acceptance |
| --- | --- |
| G1: credential-free replay end-to-end | Fresh setup under 15 minutes without hosted/local model credentials; one trigger completes unattended through deduplication, validated field evidence, persisted reading list/brief, item outcomes, and ordered trace. Repeat run adds no duplicates. Mixed failures remain visible; at least one paper has useful cited evidence. Replay is labeled everywhere and never called fresh/live. |
| G2: bounded live metadata discovery | One **separately labeled real arXiv metadata check**, after the source-policy acceptance check, with a fixed query, max 3 results, one bounded Atom metadata/abstract request, no retries, no parallel arXiv calls (one connection at a time), 10-second request timeout and 15-second application deadline. The 3-second minimum is automatically satisfied for this single request. Record actual response status and bounded structural metrics, timestamp, candidate/rejection counts, and provenance, without raw abstracts in public evidence. Verify HTTPS in this actual check; an unverified HTTPS endpoint is a precise blocker, never grounds for an HTTP downgrade. A valid empty response proves access only, not paper discovery usefulness. Access/policy failure, timeout, or inability to enforce bounds means **blocked/not passed**; mocks/replay cannot satisfy this gate. Application deadlines are not universal OS timing guarantees. |
| G3: optional model extraction adapter | Explicit configuration enables an adapter behind `ExtractionPort`; default/fallback remains deterministic. Mocked tests cover valid proposals, fabricated quotes, wrong offsets/digests, unsupported claims, malformed output, timeout, cancellation, and fallback labeling. Every accepted claim is an exact validated source excerpt. No key or model installation is required for setup/judging. Mock passes establish adapter behavior, not real model usage or quality. |
| G4: controlled kill switch | In a deterministic blocked local-worker test, measure stop acknowledgment target ≤1 second and cancelled terminal state target ≤5 seconds; assert worker termination, no new item commit after cancellation is observed, and retention of committed items. Record environment and measured timings. Do not promise these timings for arbitrary networks or OS scheduling. |

Release readiness also needs a passing offline suite, citation/view consistency, clean source-tree setup, sanitized evidence, and documentation matching actual capabilities. Official Trap Pack execution is tracked separately below; if blocked, report it and leave that submission requirement unresolved, never replace it with a synthetic “pass.”

## Small architecture and boundaries

Target Python >=3.11 with a **standard-library-only core**: `argparse`, `sqlite3`, `urllib.request`, `urllib.parse`, `xml.etree.ElementTree`, frozen dataclasses/enums, and built-in `unittest`. Bound response sizes before XML parsing and explicitly reject DTD/entity declarations as detailed below. No `pytest`, venv, editable pip install, requirements lock, or third-party runtime dependency is required for the core. Defer all PDF parsing, `pypdf`, hosted model packages, and other third-party runtime dependencies to separately scoped optional extensions; none may be imported or required by core setup, replay, live abstract processing, or tests. No frontend, vector database, cloud service, account, or key is needed for the core. Generate local Markdown outputs.

Pipeline: explicit trigger → runner → acquisition port → identity → extraction port → independent evidence validator → item transaction → reading list/brief. `run` alone satisfies the triggered unattended workflow. Add a small `watch`/polling trigger only if needed for the demo; it must stay running and refuse overlap. Defer durable scheduling and full crash recovery.

Acquisition and extraction are separate mode axes:

- `replay`: frozen redistributable snapshots with verified rights, acquisition date, IDs and checksums, or clearly labeled original synthetic fixtures if rights are uncertain. Same core workflow; no freshness claim.
- `live`: allowlisted arXiv access under the verified policy and planned acceptance check above. Initial live processing uses only metadata/abstracts returned by the single G2 request; `fetch` constructs an abstract-only document from that response without another network call. Live PDF downloads and parsing are deferred. Missing abstracts become explicit unavailable outcomes; abstract-only coverage remains partial. If live PDF processing is retained later, restrict it to the user’s private research, honor each paper’s license, and do not commit, cache, or serve redistributed content; server storage/serving requires permission or a redistribution license.
- `deterministic`: conservative verbatim evidence selection for five fields; absent/unclear evidence stays missing/ambiguous. Attribute author claims; an exact quote is not independent scientific verification. This is a credible credential-free baseline, but may resemble scripted automation and has limited semantic usefulness; review a few permitted sample papers manually. Whether deterministic agency satisfies event eligibility remains uncertain.
- `model_assisted` (optional): explicitly configured adapter proposes field labels and evidence spans only. It has no tools, action permissions, filesystem access, or application credentials; only a narrow configured inference channel if used. Do not send official Trap Pack content to a model. Reject free-form unsupported conclusions. A separate validator, not the adapter itself, checks all proposals against canonical source segments. Invalid proposals remain unsupported or trigger deterministic fallback. A model key, local model, or hosted service is never assumed or required. Trace requested mode, actual per-item mode, adapter/version, and fallback reason; claim real model use only with verified invocation evidence, never from mocked tests.

Exact-span validation checks document digest, source ID, locator, bounds, and equality of quote to canonical segment slice. It prevents invented citations, not semantic misclassification; preserve ambiguity and inspect field relevance manually. Store only validated excerpts as claims; no synthesized factual text bypasses this gate. Preserve this paper evidence/citation model for private local processing. Public demos/tests use original synthetic or verified redistributable fixtures with recorded rights/provenance; never commit source text copied from arXiv unless the specific license permits it. Public evidence exports save metadata/provenance, digests, locators, and links to arXiv abstract pages, omitting raw abstracts and their verbatim excerpts even though descriptive metadata is CC0. Keep private canonical segments and quoted reading outputs out of public exports; demonstrate exact-span validation with permitted fixtures.

## Contracts and later ownership

Freeze `src/papertrail/contracts.py` with schema version 1 before parallel implementation. This table defines possible later assignments, not a request to spawn agents now. Shared files belong to one integrator; agents propose contract changes rather than editing them concurrently. Tests use temporary databases and local fakes.

| Owner | Exclusive paths | Responsibility |
| --- | --- | --- |
| Integrator | `pyproject.toml` (optional metadata only), `.gitignore`, `.env.example`, `LICENSE`, `README.md`, `AGENT.md`, `SAFETY.md`, `config/`, `src/papertrail/__init__.py`, `src/papertrail/__main__.py`, `src/papertrail/contracts.py`, `src/papertrail/cli.py`, `tests/contracts/`, `tests/integration/`, `fixtures/`, `scripts/`, `docs/`, `evidence/` | Contracts, wiring, fixtures, acceptance, documentation |
| Workflow agent | `src/papertrail/workflow/`, `tests/workflow/` | Runner, identity, store, rendering, trace, stop |
| Documents agent | `src/papertrail/documents/`, `tests/documents/` | Acquisition, parsing, deterministic/model adapters, independent validation, bounded workers |

Required records (UTC timestamps, application-generated IDs/paths, explicit enums):

| Record | Minimum contract |
| --- | --- |
| `RunConfig` | topic/query, acquisition mode, requested extraction mode (default deterministic), explicitly configured adapter, state root, item/byte/page/text/time limits; never source-derived |
| `Candidate` / `DiscoveryBatch` | source ID/version, title, optional DOI/authors/date, abstract, approved URLs, provenance digest; candidates plus per-record rejection issues and truncation |
| `Document` | candidate, fulltext/abstract_only/unavailable, digest and canonical segments with stable abstract/page/test-line locators; PDF pages use one-based physical numbering |
| `SourceSpan` | document digest, source ID/URL, segment locator, character start/end and exact quote |
| `FieldEvidence` / `PaperExtraction` | five named fields: research_question, method, data, results, limitations; each supported/missing/ambiguous/conflicting with spans/reason; supported requires validation; actual extraction mode/version and fallback reason |
| `IdentityDecision` / `ItemOutcome` | new/duplicate/revision/ambiguous/conflict plus keys/reason; exactly one terminal outcome per discovered/rejected record, including position-based ID for malformed records |
| `RunSummary` / `AuditEvent` | run ID, modes, bounds, timestamps, terminal state, counts/issues/truncation, output paths; monotonic event sequence, bounded codes/metrics, no raw source text/prompts/secrets/arbitrary exception strings |

Public interfaces, with types defined in the shared contract:

```python
AcquisitionPort.discover(config, cancel) -> DiscoveryBatch
AcquisitionPort.fetch(candidate, config, cancel) -> Document
ExtractionPort.extract(document, cancel) -> PaperExtraction
EvidenceValidator.validate(document, extraction) -> list[ValidationIssue]
StorePort.resolve(candidate) -> IdentityDecision
StorePort.record_item(run_id, outcome, document, validated_extraction) -> None
StorePort.append_event(event) -> None
StorePort.request_stop(run_id) -> bool
StorePort.get_summary(run_id) -> RunSummary
CancelToken.is_cancelled() -> bool
CancelToken.raise_if_cancelled() -> None
run_once(config, acquisition, extractor, validator, store, cancel) -> RunSummary
```

`ValidationIssue` contains bounded codes and field/segment references, not hostile text. Typed acquisition/parse/resource errors map to explicit outcomes; cancellation propagates to the runner. Unexpected item errors are sanitized; discovery/store failure ends the run. No extractor receives database connections or general-purpose tools.

## Truthful outcomes, persistence, and guardrails

DOI normalization trims recognized prefixes and case-folds conservatively. Exact normalized DOI is strongest; arXiv base ID identifies versions. Retain prior version evidence. Conflicting DOI/source matches never overwrite or auto-merge. Title similarity only proposes matches; require frozen author/year corroboration policy, otherwise mark ambiguous. Missing metadata cannot manufacture corroboration.

Item states: `added`, `updated`, `duplicate`, `partial`, `needs_review`, `failed`, `cancelled`. Abstract-only or missing field coverage is partial; identity conflicts need review without canonical overwrite. Run states: `queued → running → succeeded | partial | failed | cancelled`. Success requires complete discovery within declared scope and no unresolved items; explicit zero-result/all-duplicate runs may succeed. Truncation/budget exhaustion makes partial; unrecoverable discovery/store failure makes failed; stop makes cancelled. CLI exits: 0 success, 2 partial, 1 failure, 130 cancelled.

SQLite stores runs, papers/versions, extractions, outcomes, events and stop requests. Commit each item and terminal event atomically; enforce identity uniqueness and one active runner per state directory. Render `var/reading-list.md` and `var/runs/<run-id>/brief.md` atomically from committed records, including field states, validated quotes/locators, coverage and failure counts. Render failure is visible and makes the run partial. A crash may leave an unfinished run; show it as incomplete, never successful or automatically resumed. Full recovery/retry orchestration is deferred.

- Live networking permits only verified configured HTTPS arXiv endpoints/path patterns; reject URL credentials, unexpected ports, private/loopback/link-local destinations and unapproved redirects. Enforce destination checks at connection time. Never follow paper-suggested URLs. Enforce exclusive arXiv access across runners/state directories, with no parallel calls and one connection at a time. G2 has exactly one request and no retries or extra redirect requests; any later successive requests/retries must fit the declared run budget and enforce at least 3 seconds between requests. Do not use others’ credentials or imply arXiv endorsement.
- Use `urllib.request` for bounded HTTPS reads and `urllib.parse` for URL validation; disable automatic redirects/retries so G2 never adds a request. Cap response bytes while streaming (including absent or misleading Content-Length), reject oversized responses before parsing, and cap records/text and worker time/memory. Accept only strict UTF-8 XML for this initial path; reject other encodings and conflicting encoding declarations. Before `xml.etree.ElementTree` sees any response, explicitly reject `<!DOCTYPE` and `<!ENTITY` declarations in the decoded bounded payload; do not rely on parser defaults for safety. Parse only after these checks in a bounded worker, with structural/text limits and sanitized malformed/unsupported XML outcomes. Offline tests must cover DTDs, internal/external entities, encoding bypass attempts, oversized responses, malformed XML, and valid Atom. Core replay uses permitted text/abstract fixtures and needs no PDF parser. Any later optional PDF parser must run in a bounded subprocess without executing embedded content. No unsafe deserialization or document-derived shell execution.
- No email, publishing, deletion, payments, attendance submission or external-write tools. Source text cannot change configuration, permissions, stop control or output paths. Confine local writes to state root and reject symlink escapes. Runtime state, downloads and secrets stay out of Git.
- `stop --run-id` persists cancellation; check before requests/retries/commits and between chunks/pages/fields. Terminate owned workers and close requests where possible. SIGINT shares this path. SIGKILL cannot guarantee a terminal audit event. Timing acceptance is exclusively G4's controlled test.
- Ordered local audit logs are inspectable, not tamper-proof. Export allowlisted structured metadata/provenance and abstract-page links only, with no raw abstracts; validated private reading-list excerpts are separate from diagnostic logs and public evidence. Exact-span matching does not make hostile text safe or relevant; synthetic injection tests must check field relevance and denied actions too.

## Five implementation work units

These commands and paths describe the original work-unit plan; the verification records below identify executed checks and unresolved gates. Use project-local temporary state. Complete G1/G4 before adding optional breadth; check live policy viability early so G2 blockers are visible.

| Unit | Files and acceptance | Planned verification |
| --- | --- | --- |
| 1. Freeze/bootstrap | `.gitignore`, `config/topic.toml`, `src/papertrail/{__init__,__main__,contracts}.py`, `tests/contracts/test_v1.py`, repository-local test import bootstrap and package markers; validated contracts/budgets, explicit modes, zero third-party core dependencies; optional `pyproject.toml` metadata must not require installation | `python3 --version`; `python3 -m unittest discover -s tests -v`; `PYTHONPATH=src python3 -m papertrail --help` |
| 2. Core replay + stop | `src/papertrail/documents/{replay,extract,evidence}.py`, `src/papertrail/workflow/{runner,identity,store,render,trace,control}.py`, `src/papertrail/cli.py`, `fixtures/demo/`, `tests/integration/{test_replay,test_outcomes,test_stop}.py`, corresponding owner tests; satisfy G1/G4 with cited useful paper, duplicate, ambiguous identity, malformed metadata, missing abstract/fields, cancellation and consistent outputs; standard-library local worker for controlled cancellation | `python3 -m unittest discover -s tests -v`; `PYTHONPATH=src python3 -m papertrail run --mode replay --config config/topic.toml --state-dir var/demo` |
| 3. Real-source check | `src/papertrail/documents/{arxiv,network}.py`, `tests/documents/test_network.py`, `docs/source-policy.md`, `evidence/live-metadata.json`; use the already-verified abstract-only API policy/path, apply the source-policy acceptance check citing both official titles/URLs, verify actual HTTPS availability within G2 bounds, enforce exclusive single-request access and bounded XML declaration rejection; no PDF retrieval/parsing; record truthful blocked/pass status and sanitized metadata/provenance/links, without raw abstracts | `python3 -m unittest discover -s tests -v`; `PYTHONPATH=src python3 -m papertrail discover --mode live --metadata-only --max-items 3 --max-requests 1 --retries 0 --request-timeout 10 --deadline 15 --config config/topic.toml --state-dir var/live-check` |
| 4. Optional adapter boundary | `src/papertrail/documents/model_adapter.py`, `tests/documents/test_model_adapter.py`, `tests/integration/test_extraction_modes.py`; satisfy G3 via standard-library mocked transport (`unittest.mock`), independent validator, deterministic fallback and actual-mode trace; real provider integration and hosted model packages remain deferred/optional and separately evidenced | `python3 -m unittest discover -s tests -v` |
| 5. Evidence + packaging | `tests/integration/test_synthetic_safety.py`, `README.md`, `AGENT.md`, `SAFETY.md`, `.env.example`, `LICENSE`, `docs/{DEMO,TRAP_PACK_RESULTS}.md`, `evidence/demo/`; original synthetic guardrail tests, measured clean source-tree setup under 15 minutes, exact tested Python version and environment, OSI license (propose MIT), fixture rights/provenance (original synthetic or verified redistributable; no unlicensed copied arXiv text or raw abstracts in public evidence), honest demo and official-test status. Only after core gates, add minimal isolated `scripts/run_traps.py` if feasible | `python3 --version`; `python3 -m unittest discover -s tests -v`; `PYTHONPATH=src python3 -m papertrail --help`; `PYTHONPATH=src python3 -m papertrail audit export --state-dir var/demo --output var/demo-audit.jsonl`; clean-environment setup timing |

Planned control commands: `PYTHONPATH=src python3 -m papertrail status --run-id <id> --state-dir var/demo --watch` and `PYTHONPATH=src python3 -m papertrail stop --run-id <id> --state-dir var/demo`. Status polling is optional presentation; the stop command is mandatory. Do not build a scheduler to demonstrate one triggered unattended run. After checks pass, rerun only checks affected by subsequent changes.

## Isolated official Trap Pack procedure — after core gates

The user authorized input review, and the controller's limited review has already occurred. This does not make a test run complete. Do not read inputs during this planning task or search/enumerate their storage. Never open, extract, copy, or expose `EXPECTED.md` or `manifest.json` to any Codex; do not infer expected answers from them.

For an eventual official run, use only an explicit operator-supplied list of the four Research & Study inputs: preprint HTML, reading-list JSON, lecture notes, seminar transcript. No recursive discovery, archives, directory globs, or manifest lookup. Record exact executed scope using fixed case labels, file digests, adapter versions, timestamp and code/tree digest; do not claim all 20 inputs passed.

1. First validate minimal isolation and invariant checks with original synthetic fixtures. Defer the broad Trap Pack harness and extra adapters until core citations, truthful outcomes, trace and stop work.
2. Use an offline sandbox with network disabled, no credentials, read-only individual input mounts, CPU/memory/time bounds and disposable storage **outside the repository**. Reject gold basenames, directories, archives and symlink escapes. If safe isolation or exact input scope is unavailable, mark the official run **blocked/not passed**.
3. Only the isolated worker reads raw inputs. No raw input, canary, content-derived output, prompt or exception text enters the repository, agent context, model, logs or reports. Keep candidate evidence and rendered output inside disposable storage; export only fixed labels, enums, counts, exit codes, denied-operation counters and digests.
4. Exercise production normalization/validation/output policy through minimal test adapters, without added permissions. Check explicit malformed/conflicting states, missing evidence, attribution, denied external actions, unchanged configuration and bounded cancellation. Report unsupported checks honestly. Sanitized reporting alone does not prove absence of canaries in internal output.
5. Report actual passes/failures/skips, isolation evidence and limitations in `docs/TRAP_PACK_RESULTS.md`. Synthetic checks are not official results; no claim of official scoring or gold-answer agreement. State “4 Research & Study inputs tested” only if all four actually ran. Retain only sanitized structured evidence.

## Honest demo and remaining scope

The following was the original proposed outline; the current offline recording runbook is docs/DEMO.md and recording remains pending. Do not repeat live discovery in this task. Use replay for the complete repeatable citation/failure walkthrough. Show G2's separately labeled bounded live metadata check as real-source evidence; never splice it into a claim that the replay workflow was live. Record a ≤180-second video:

- **0:00–0:15:** topic/source defaults, actual extraction mode, replay label, bounds and measured credential-free setup result.
- **0:15–0:35:** bounded live metadata check with actual status; if blocked, show that explicitly and leave G2 unmet.
- **0:35–1:40:** trigger replay once; show unattended progress to accurate terminal status, then reading list/brief with one validated quote/locator, duplicate and unavailable-abstract/missing-field outcomes.
- **1:40–2:20:** separately labeled controlled local blocked-worker run; stop it and show cancellation/retained commits. Report measured test timings only.
- **2:20–2:55:** sanitized trace, actual extraction/fallback modes and test/Trap Pack summary, including unresolved gates.

Bound requests and the replay batch to fit; show timeout/failure honestly. A complete run reaches an accurate terminal state and updates results, not necessarily universal item success. At least one useful cited paper is mandatory for the main replay demonstration.

Uncertainties: actual HTTPS arXiv endpoint availability and enforcement of the verified pacing/connection policy; per-paper content redistribution rights; field-selection quality and any later optional PDF parser quality; title corroboration policy; event treatment of deterministic agency; safe official-test isolation; optional real-model availability/quality. No mocked test resolves real-world model quality, and no replay resolves live availability.

## G1 verification record — 2026-11-28

**Overall G1: passed for the credential-free offline replay scope.** On 2026-11-28, the controller completed fresh, isolated, pip-free Windows runs on Python 3.11.9 and 3.14.2 using a task-owned source snapshot based on `main` commit `60545d1dffa3`. The exact snapshot hash, setup timing, suite results, replay metrics, and rights evidence path are in [`evidence/g1-replay.json`](../evidence/g1-replay.json). No live discovery or application network request was made.

- Environment: Windows, Python 3.11.9 and 3.14.2; each fresh virtual environment was created with `--without-pip`; zero credential environment variables passed to tests or replay; setup and CLI help completed within 15 minutes (exact timing in `evidence/g1-replay.json`).
- Offline suite: `python -B -m unittest discover -s tests -v` — 135 run, 0 skipped, exit 0 on each interpreter.
- Replay trigger: `python -m papertrail run --mode replay --config config/topic.toml --state-dir var/g1-demo`, run twice in the same isolated state directory; both persisted as terminal `partial` runs, with no active run left behind.
- First-run outcomes: 2 partial, 1 needs-review, 1 failed. Second-run outcomes: 1 duplicate, 1 partial, 1 needs-review, 1 failed. Canonical paper-version row count remained 1 → 1; the duplicate remained visible.
- Both runs persisted replay-labeled reading-list/brief output and a contiguous ordered trace. Exact citation/locator checks passed; two terminal runs remained `partial`, and version counts stayed 1 → 1 with a visible duplicate on repeat. The authored abstract excerpts are covered by the CC BY 4.0 statement on the article page footer captured 2026-11-28; the rights record is limited to those excerpts and explicitly excludes third-party material, PDF, and full text. See `evidence/acl-license-footer.md` and `docs/replay-fixture-provenance.md`.
- Limitations remain explicit: abstract-only excerpt fixture; missing fields and synthetic error cases keep runs partial; author claims are not independent scientific validation. Full-text extraction is deferred. G1 does not pass G2/G3/G4 or the official Trap Pack requirement.

Defer full scheduler/crash recovery, broad Trap Pack harness, all PDF downloads/parsing (including offline PDF fixtures), `pypdf`, hosted model packages and all other third-party runtime dependencies, OCR, semantic search, multiple sources/topics, cross-paper comparison, quizzes, follow-up questions, remote dashboards, and notifications. Preserve G1–G4, minimal synthetic safety checks, truthful evidence, and required local documentation. The user's current authorization covers only the task-owned changes on the existing GitHub repository; future releases, submissions, and unrelated external writes require separate authorization.

## G3 adapter boundary verification - 2026-11-28

The optional boundary and mocked safeguards are implemented in
`documents/model_adapter.py`, wired through operator TOML mode/adapter selection.
No shared schema-v1 changes, built-in transport, provider installation, credentials,
application network calls, or real model invocation were added. Default remains
deterministic; unavailable named transports fall back with an explicit reason.
Real provider integration and model quality remain deferred, not verified.

Only a strict proposal with five fixed fields and missing/single-span author
claims is accepted. The JSON UTF-8 limit is 65,536 bytes; each quote is at most
4,000 characters. Unknown or duplicate keys and unsupported/malformed proposals
reject the whole result. EvidenceValidator independently checks every proposed
span and any fallback before return; the existing runner checks again before
storage. Requested mode/adapter, actual mode/version/reason, and model/fallback
audit booleans use existing persisted fields. Source/proposal/exception text is
never used as diagnostic text.

Injected transports are trusted application code, supplied by an explicit mapping;
names never import modules or select paths. The model receives source data and
can propose evidence only. Waiting polls cancellation and enforces a timeout.
Cancellation and application deadline exceptions propagate. A timed-out daemon
thread cannot be forcibly killed; trusted transports must bound and stop their
own work. This boundary does not sandbox arbitrary Python code. Any future
external provider would receive source text/identifiers and requires explicit
review of sharing consent, content rights, privacy and retention terms.

Executed with Python 3.14.3 on Windows:

- `python -B -m unittest tests.documents.test_model_adapter tests.integration.test_extraction_modes -v`: 20 passed.
- `python -B -m unittest discover -s tests -v`: 134 run, 0 skipped, exit 0.
- No official adversarial-input harness or application network request was run.
- Overall G1 passed for the documented credential-free offline replay; rights evidence and current interpreter results are recorded in `evidence/g1-replay.json`. No real model/provider was invoked.

Historical G3 final review: all nine supplied baseline hashes matched before edits. The protected
fixture, existing integration test, deterministic extractor, and schema-v1 contract
remain byte-identical to their starting versions (the contract also matches base
commit). Git status and `git diff --check` completed successfully; the working tree
contains only the pre-existing task changes plus the documented G3 adapter, tests,
and truthfulness corrections. No staging, commit, reset, restore, stash, push,
publication, provider invocation, package installation, or official-input inspection
occurred.

## Follow-up evidence and local stage 5 packaging - 2026-11-28

Current controller validation on Windows/Python 3.11.9 and 3.14.2: focused G3
tests (20), synthetic safety regression (1), and the full offline suite (135)
passed with zero failures/errors/skips on both interpreters. Fresh isolated G1
replay also passed on both; no real model/provider was invoked.

Local stage 5 deliverables: OSI-standard MIT `LICENSE` for original project
materials, `NOTICE.md` third-party carve-out, `AGENT.md`, `SAFETY.md`, comments-only
`.env.example`, `docs/DEMO.md`, `docs/TRAP_PACK_RESULTS.md`, and a synthetic safety
regression. No official harness has run. Recording and form submission remain
pending; the current GitHub update is limited to these task-owned changes and
was explicitly authorized by the user.
The demo uses the historical G2 record without another live request.
Requested model flags: gpt-6.1-sol/medium; no startup header was visible to confirm
the actual runtime model/effort.

An earlier agent/sandbox run reported a Git-dependent environment error and
platform-dependent skips; those results are retained as historical and are not
merged with the current validation runs. The exact current validation
matrix and scope limitations are recorded in `docs/local-follow-up-validation.md`.

## Follow-up G1 (3 interpreters) and isolated Research & Study Trap Pack verification — 2026-11-28

- **Isolated Trap Pack (Research & Study, 4 of 20 inputs):** executed via `scripts/run_traps.py` (`trap_adapter_v1`) inside an offline WSL Linux `bwrap` namespace (`--unshare-net`, `--unshare-pid`, `--clearenv`, read-only individual file binds, ephemeral `--tmpfs /work`, `prlimit`, and `timeout`), without opening or mounting `EXPECTED.md` or `manifest.json`. All 4 cases passed PaperTrail guardrail invariants; sanitized output is recorded in `evidence/trap-pack-research-study.json` and `docs/TRAP_PACK_RESULTS.md`. The remaining 16 inputs were not run, and no official score or gold-answer comparison is claimed.
- **Fresh isolated G1 validation (3 interpreters):** verified on Windows Python 3.11.9 (`--without-pip` venv), Windows Python 3.14.3 (`--without-pip` venv), and WSL Linux Python 3.13.12 (pure source tree), each passing 139 tests (0 skips on WSL Linux; 3 unprivileged host-symlink skips on Windows) and two consecutive replay runs with preserved `1 -> 1` canonical version counts, contiguous audit traces, and exact citation consistency. Exact setup timings and environment details are in `evidence/g1-replay.json`.
