# PaperTrail agent behavior

PaperTrail is a local literature-monitoring prototype. The background
`InboxWatcher` detects new or changed local files, resolves paper identity,
extracts five research fields, independently validates exact source spans,
commits item outcomes to SQLite, and updates a reading list. Uploaded files are
staged into the inbox and wake the watcher automatically. No human decision is
needed between a valid upload trigger and its terminal run.

Default acquisition is credential-free offline replay; default extraction uses
conservative English labels. Natural prose needs optional model assistance for
useful coverage. Abstract-only inputs remain `partial`; missing spans stay
missing. DOI/source conflicts require review; repeated papers expose duplicates.
A matched quote proves citation integrity, not field relevance or scientific
truth. The baseline in `docs/QUALITY_EVALUATION.md` records semantic errors too.

The standard-library `OpenAITransport` is implemented. The web UI accepts a key
into server-process memory only, or uses `OPENAI_API_KEY`; keys are not persisted
to files, SQLite, or browser storage. Explicit `openai` selection sends canonical
source text and identifiers to `api.openai.com`. Arbitrary adapter names select
only explicitly injected trusted callables, never dynamic imports. Transports
have no agent tools or external action interface. They are trusted Python, not
sandboxed code; timed-out threads cannot be forcibly killed. See `SAFETY.md`.

Runtime documents, quotes, and videos stay under ignored `var/`. Public evidence
contains structural metrics, hashes, metadata, and review judgments without raw
abstracts or keys. The loop has an Emergency Stop and ordered run events. It has
no durable scheduler or automatic crash recovery; watcher file hashes are in
memory, while paper identity/version deduplication is persistent. There is no
email, publishing, payment, or other external write tool. Local workspace reset
is a separate user-confirmed UI action.

The explicit CLI-only live command makes one bounded arXiv metadata request.
It is separate from inbox monitoring and the optional model call. Do not repeat
the historical G2 network check as part of offline validation.

G1 passed on 2026-11-28 for fresh pip-free replay on Windows Python 3.11.9 and
3.14.3 and WSL Linux Python 3.13.12 (139-test historical suite). Later local
tests cover the web UI, provider transport, and watcher. Four Research & Study
Trap Pack inputs passed isolated offline WSL bwrap guardrail checks without
gold-file inspection; the other 16 inputs were not run. No official score is
claimed. See `docs/local-follow-up-validation.md` and `docs/TRAP_PACK_RESULTS.md`.

The main demo exists: `var/demo-video/papertrail-demo-2026.mp4` (112.304 s,
1920 x 1080). Separate sampled-screen evidence demonstrates a fresh autonomous
inbox run and a duplicate trigger; see `docs/DEMO.md` and
`evidence/autonomy-companion.json`. These captures show a post-completion watcher
stop, not an in-flight model cancellation. Form submission is not evidenced
here. Videos remain local; no publishing is implied.
