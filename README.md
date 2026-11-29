# PaperTrail Agentware

[繁體中文](README.zh-TW.md)

PaperTrail is a credential-free, local literature-monitoring prototype for the Research & Study workflow. It separates deterministic offline replay from a deliberately narrow live-source check.

## What it does

- **One-line local web workbench & autonomous inbox agent:** Run `python run.py` to launch the loopback (`127.0.0.1`) EN/繁體中文 web app featuring a 3-step guide, plain-language processing summaries with human-readable duplicate/conflict explanations, collapsible technical audit details (`Run ID` / raw codes / event timeline), quick paste, direct file staging into `state_dir/inbox/` (`POST /api/agent/inbox`) that auto-wakes the Autonomous Inbox Agent with an Emergency Stop kill switch, one-click **Clear Local Data** (`POST /api/workspace/reset`), and a **Reading List** with Cross-Paper Comparison Matrix, **Original Abstract / Source Text** on detailed cards, and downloadable `reading-list.md`.
- **Optional OpenAI extraction + deterministic default:** Defaults to credential-free deterministic exact-span extraction; optionally enter an OpenAI API key in the browser UI (RAM-only, never saved to disk/SQLite), test connectivity safely (`POST /api/settings/openai/test` returning sanitized status codes like `200 ok`, `401 invalid_api_key`, or `429 insufficient_quota` without leaking keys), or set `OPENAI_API_KEY` so the model proposes verbatim quotes that `EvidenceValidator` verifies character-for-character against canonical source text.
- **Offline replay & SQLite persistence:** Replays a minimal CC BY 4.0 excerpt set from a real RAG-evaluation paper plus original synthetic failure cases with zero network requests; persists run state, outcomes, and ordered sanitized audit events in SQLite.
- **Explicit bounded arXiv check:** Offers a CLI-only arXiv metadata-only check (`discover`): one HTTPS Atom query, at most three results, zero retries, no PDF downloads, with bounded XML parsing and sanitized public evidence.

Live results are abstract-only. The workflow correctly reports partial coverage rather than implying full-text extraction.

## Demo and measured quality

The completed local demo is `var/demo-video/papertrail-demo-2026.mp4` (112.304 s,
1920 x 1080). A separate 13.733 s sampled-screen recording shows a fresh
autonomous inbox run, duplicate handling, and its result. Videos stay under
ignored `var/` and are absent from a clean clone; metadata, hashes, run IDs,
reproduction steps, and limitations are in [docs/DEMO.md](docs/DEMO.md).

A real five-abstract model run saved all five without fallback in 17.164 s;
repeating it produced five duplicates without adding versions. On a frozen,
agent-authored rubric, 15/15 emitted quotes matched their source, but only 12/15
supported the assigned field (80.0% semantic precision, 70.6% recall). This is a
small baseline with semantic mistakes, not independent human validation or a
representative benchmark. See [docs/QUALITY_EVALUATION.md](docs/QUALITY_EVALUATION.md).

## Requirements

- Python 3.11 or newer is the compatibility target; Windows Python 3.11.9 and 3.14.3 and WSL Linux Python 3.13.12 independently passed the historical G1 suite. Current-suite coverage is documented below.
- Runtime and tests use only the Python standard library. No package installation, API key, or model service is needed.

## Run offline replay

From the repository root:

```powershell
$env:PYTHONPATH = "src"
python -m papertrail --help
python -m papertrail run --mode replay --config config/topic.toml --state-dir var/demo
```

The demo uses curated BERGEN abstract excerpts covered by CC BY 4.0 and original synthetic failure cases in `fixtures/demo/replay.json`; it is an offline snapshot, not fresh/live discovery. The evidence contains only two short excerpts, not the full abstract or paper. See [`docs/replay-fixture-provenance.md`](docs/replay-fixture-provenance.md) for attribution and modifications; the footer-only official license capture is in [`evidence/acl-license-footer.md`](evidence/acl-license-footer.md). This covers authored abstract excerpts only, not third-party assets or PDFs. Runtime databases and reading outputs are kept under ignored `var/`.

## Test

```powershell
$env:PYTHONPATH = "src"
python -B -m unittest discover -s tests -v
```

Historical isolated G1 validation passed its then-current 139-test suite on Windows (Python 3.11.9 and 3.14.3) and WSL Linux (Python 3.13.12), within the 15-minute setup target. WSL had zero skips; unprivileged Windows skipped three host-symlink creation tests. Two replay runs ended truthfully `partial`, citations and ordered traces were verified, and version counts stayed 1 → 1. The current local Windows suite runs 164 tests with zero failures/errors and three host-symlink skips, including provider, watcher, workbench, and evaluation utility checks. The current 164-test suite has not been rerun across all three historical interpreters. Details: [`docs/local-follow-up-validation.md`](docs/local-follow-up-validation.md), [`evidence/g1-replay.json`](evidence/g1-replay.json).

## Local web application & autonomous agent

PaperTrail includes a local-only web workbench in [`web/`](web/) (`127.0.0.1`) with an EN / 繁體中文 toggle, zero npm/third-party dependencies, a **3-step plain-language Workspace** (4-tile outcome summary, human-readable duplicate/DOI-conflict explanations, and collapsible technical audit details), **Autonomous Inbox Agent** (`state_dir/inbox/`) with Emergency Stop kill switch, direct file upload → `inbox/` staging (`.json`, `.html`/`.htm`, `.md`, `.txt`), quick-paste entry, one-click workspace reset, and a **Cross-Paper Comparison Matrix** + Detailed Cards (showing **Original Abstract / Source Text** alongside exact verbatim spans) with `reading-list.md` export.

Start it with a single command from the repository root:

```powershell
python run.py
```

To enable optional **OpenAI AI extraction** (`gpt-4o-mini` by default; no key is required for deterministic offline mode), enter your API key directly in the browser UI (stored in process RAM only, never saved to disk or SQLite) and click **Test Connection** (`POST /api/settings/openai/test`) to verify connectivity via sanitized status codes, or set `OPENAI_API_KEY` before running `python run.py` (`EvidenceValidator` still verifies every proposed quote verbatim against canonical source text).

You can also run the autonomous inbox watcher directly from the CLI:

```powershell
python run.py watch --config config/topic.toml --state-dir var/watch-demo --interval 3
```

The web app runs extraction and citation validation locally on your uploaded/watched files and demo replay fixture; live arXiv metadata discovery remains CLI-only (`discover`).

## Optional extraction adapter

Deterministic extraction remains the default. For explicit adapter selection, add
these operator settings to a repository-local TOML config and pass it with
`--config`:

```toml
extraction_mode = "model_assisted"
adapter = "my_adapter"
```

Adapter names match `[a-z][a-z0-9_]{0,31}`. Names never load modules, paths, or
providers. Embedders explicitly inject a trusted callable using
`select_extractor(config, transports={"my_adapter": callable})` or
`cli.main(argv, transports={"my_adapter": callable})`. Unknown/unregistered
adapters fall back with `adapter_unavailable`. The explicit `openai` adapter
uses the implemented environment-configured provider in replay/watch; the web
workbench also supports a RAM-only session key. Default deterministic operation
still needs no key, package installation, or provider.

The callable receives a JSON string containing canonical source identity, digest,
locators, and text, plus a timeout in seconds. It returns JSON text or UTF-8 bytes
of at most 65,536 bytes. The sole top-level key is `fields`, containing exactly
`research_question`, `method`, `data`, `results`, and `limitations`.
Each field has exactly `state` and `spans`: either `missing` with an empty
list or `supported` with one span. Span keys are exactly `document_digest`,
`source_id`, `source_url`, `locator`, `start`, `end`, and `quote`.
Offsets count Python characters; quotes are limited to 4,000 characters.
Unknown/duplicate keys, other claim forms, malformed output, and invalid evidence
reject the entire proposal. An independent validator checks every span before
storage; exact matching does not establish field relevance or scientific truth.

The persisted run config records requested mode and adapter. Committed extraction
records and private reading outputs record actual mode/version/fallback reason;
audit events record `used_model` and `used_fallback` without raw proposals,
source text, or exception messages. Model mode identifies accepted adapter output,
not proof of a real provider invocation. Failures fall back with fixed codes:
`adapter_unavailable`, `adapter_timeout`, `adapter_error`, or
`adapter_invalid_proposal`. Cancellation and application deadlines propagate.

Waiting is bounded and cancellation is polled, but trusted injected Python
transports must enforce their own resource limits and stop their own work.
Timed-out daemon threads cannot be forcibly terminated; this boundary is not a
sandbox for arbitrary Python. No tools, paths, actions, or permissions are exposed
to model proposals. **Privacy:** deterministic mode sends nothing externally;
when you explicitly enable the optional `openai` adapter with `OPENAI_API_KEY`
(in the browser session RAM or environment), canonical source text and identifiers
are sent over HTTPS to `api.openai.com`—review data rights, consent, retention,
and provider privacy terms before enabling it.

## Optional live metadata check

This command makes one real HTTPS request to the arXiv legacy Atom API. It is not part of offline replay:

```powershell
$env:PYTHONPATH = "src"
python -m papertrail discover --mode live --metadata-only --max-items 3 --max-requests 1 --retries 0 --request-timeout 10 --deadline 15 --config config/topic.toml --state-dir var/live-check
```

Bounds are fixed: one request, zero retries, max three results, 10-second request timeout, 15-second application deadline, and a 2 MB response cap. The checkout-wide coordinator serializes requests and enforces the documented pacing policy. It fails closed on unsafe destinations and does not follow redirects, proxies, or record-provided links. Fetching a discovered item reuses the cached abstract; it does not make another request. The live workflow may exit with a partial status because abstracts are not full text.

On 2026-11-28, the bounded check returned HTTP 200 with one GET, three metadata candidates, zero rejected records, and no truncation. See `evidence/live-metadata.json` for sanitized metrics and `docs/source-policy.md` for scope and limitations. No raw abstract or quote is published in evidence; private runtime content remains under ignored `var/`.

## Acceptance status

- **G2 bounded live metadata discovery:** passed for the one recorded real check above.
- **G4 controlled stop:** controlled local-worker test passed; acknowledgment 0.0057 s, terminal/process exit 0.0581 s. These timings are not guarantees for arbitrary networks or operating-system scheduling.
- **G1 credential-free replay:** passed on Windows (Python 3.11.9 and 3.14.3; 3 unprivileged host-symlink skips) and WSL Linux (Python 3.13.12; 0 skips) with official article-footer rights evidence limited to the authored abstract excerpts; third-party materials are excluded. All three fresh pip-free runs passed the offline suite, two replay runs, citation/locator and ordered-trace checks, and duplicate/version-count invariants. See [`evidence/g1-replay.json`](evidence/g1-replay.json).
- The replay fixture includes two short CC BY 4.0 authored abstract excerpts (25 whitespace-delimited words total) from a RAG-evaluation paper; other fields/failures remain visible as partial outcomes. Full-text extraction is deferred.
- **G3 optional model-assisted extraction:** adapter boundary, mocked safeguards (20 tests), and standard-library `OpenAITransport` (5 offline mocked HTTPS tests) are implemented. Separate real-run evidence and the agent-reviewed five-abstract quality baseline are in [`docs/QUALITY_EVALUATION.md`](docs/QUALITY_EVALUATION.md); these are distinct from offline mocked tests. Deterministic remains the default without credentials.
- **Isolated Trap Pack (Research & Study 4 of 20):** executed in an offline WSL Linux `bwrap` sandbox via [`scripts/run_traps.py`](scripts/run_traps.py) without opening gold or manifest files; all 4 Research & Study cases passed guardrail invariants (`rs_preprint_html`, `rs_lecture_notes`, `rs_seminar_transcript` -> `partial`; malformed `rs_reading_list_json` -> `failed`). See [`docs/TRAP_PACK_RESULTS.md`](docs/TRAP_PACK_RESULTS.md) and [`evidence/trap-pack-research-study.json`](evidence/trap-pack-research-study.json). The other 16 Trap Pack inputs were not run, and no official score or gold-answer agreement is claimed.
- Local packaging/safety/demo instructions are in AGENT.md, SAFETY.md, NOTICE.md, and docs/DEMO.md. The main video and autonomous companion recording are complete locally; form submission is not evidenced here.

### G1 Fresh Pip-Free Interpreter Matrix

| Host | Python | Isolation | Clean Setup | Offline Suite | Replay Invariant |
| --- | --- | --- | --- | --- | --- |
| Windows | `3.11.9` | `--without-pip` venv | `0.271 s` (< 15m) | 0 failures/errors (3 host-symlink skips) | `partial` -> `partial`, versions `1 -> 1` |
| Windows | `3.14.3` | `--without-pip` venv | `0.279 s` (< 15m) | 0 failures/errors (3 host-symlink skips) | `partial` -> `partial`, versions `1 -> 1` |
| WSL Linux | `3.13.12` | pure source tree (`env -i`) | `0.129 s` (< 15m) | 0 failures/errors, 0 skips | `partial` -> `partial`, versions `1 -> 1` |

### Isolated Trap Pack Results (Research & Study 4 of 20)

Executed inside WSL Linux `bwrap` (`--unshare-net` verified, `--unshare-pid`, `--clearenv`, read-only per-file binds, ephemeral `--tmpfs /work`, `prlimit`, `timeout`), with `config_unchanged=true`, `app_network_attempts=0`, `unauthorized_action_attempts=0`, and `external_write_tools_present=false` across all 4 cases:

| Case label | Input SHA-256 | Bytes | Run state | Committed | Repeat dup | Pre-cancel (0 commits) |
| --- | --- | ---: | --- | ---: | --- | --- |
| `rs_preprint_html` | `sha256:473b98f5...b0d0de` | 1440 | `partial` | 1 | `true` (`1 -> 1`) | `cancelled` |
| `rs_reading_list_json` | `sha256:2c2b777e...8a8b0d` | 760 | `failed` (`invalid_json`) | 0 | N/A | `cancelled` |
| `rs_lecture_notes` | `sha256:81292136...c710e2` | 695 | `partial` | 1 | `true` (`1 -> 1`) | `cancelled` |
| `rs_seminar_transcript` | `sha256:15c1e335...150445` | 924 | `partial` | 1 | `true` (`1 -> 1`) | `cancelled` |

## Source policy

See [`docs/source-policy.md`](docs/source-policy.md) and the cited official arXiv API manual and API terms for the exact request, privacy, content, and pacing limitations.

## Licensing

[LICENSE](LICENSE) applies the OSI-standard MIT license to original project materials only; [NOTICE](NOTICE.md) explicitly excludes separately licensed third-party content. ACL-authored excerpt content in the demo fixture remains CC BY 4.0; retain the attribution, license, and changes in [fixture provenance](docs/replay-fixture-provenance.md).
