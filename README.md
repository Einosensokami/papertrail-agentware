# PaperTrail Agentware

PaperTrail is a credential-free, local literature-monitoring prototype for the Research & Study workflow. It separates deterministic offline replay from a deliberately narrow live-source check.

## What it does

- Replays original synthetic records offline; the demo fixture is not real research or scientific evidence.
- Extracts conservative, exact-span evidence for structured notes and validates citations against canonical source text.
- Persists run state, outcomes, and ordered events in SQLite; supports a durable stop signal and committed-state rendering.
- Offers an explicitly labeled arXiv metadata-only check: one HTTPS Atom query, at most three results, no retries, no PDF downloads, with bounded response parsing and sanitized public evidence.

Live results are abstract-only. The workflow correctly reports partial coverage rather than implying full-text extraction.

## Requirements

- Python 3.11 or newer is the compatibility target; this checkout was tested with Python 3.14.3 on Windows.
- Runtime and tests use only the Python standard library. No package installation, API key, or model service is needed.

## Run offline replay

From the repository root:

```powershell
$env:PYTHONPATH = "src"
python -m papertrail --help
python -m papertrail run --mode replay --config config/topic.toml --state-dir var/demo
```

The demo uses only the original synthetic fixture at `fixtures/demo/replay.json`. Runtime databases and reading outputs are kept under ignored `var/`.

## Test

```powershell
$env:PYTHONPATH = "src"
python -B -m unittest discover -s tests -v
```

Latest verified result: **114 tests passed** on Python 3.14.3.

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
- **G1 end-to-end release acceptance:** not yet verified.
- **G3 optional model-assisted extraction:** not implemented; deterministic extraction remains the configured path.
- Official Trap Pack results and full release packaging are not claimed here.

## Source policy

See [`docs/source-policy.md`](docs/source-policy.md) and the cited official arXiv API manual and API terms for the exact request, privacy, content, and pacing limitations.
