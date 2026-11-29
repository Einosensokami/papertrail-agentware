# Safety boundaries and limitations

All paper text, metadata, and model proposals are untrusted data. They cannot
modify operator configuration, select transports, authorize actions, or expand
the application tool surface. Exact-span validation checks source identity,
digest, locator, offsets, and quote equality before evidence is stored.
It does not prove semantic relevance, scientific truth, or full resistance to
prompt injection.

Offline replay makes no application network requests. Explicit live discovery
uses a fixed HTTPS arXiv metadata endpoint/query, one request, zero retries,
at most three results, bounded bytes/XML/text, a ten-second request budget,
and a fifteen-second application deadline. Record-supplied links are not
followed; no PDF fetching is implemented. Details and coordinator limitations
are in docs/source-policy.md. One historical G2 pass establishes only that
recorded check, not continuing availability or universal network guarantees.

CLI paths are confined to the checkout and state uses transactional SQLite
commits and one active runner per state directory. Source data has no command
execution or external write interface. Local reading outputs contain quoted
evidence; keep var/ private. CLI/events omit raw text and arbitrary exceptions.
The implemented optional OpenAI transport sends canonical text/identifiers to
`api.openai.com` when explicitly enabled with a session or environment key.
Session keys remain in server-process memory, not files, SQLite, or browser
storage. Deterministic mode does not send source text externally.

Model names select an explicit operator-supplied mapping, never imports or paths.
The independent validator checks proposals and fallback output. Invalid proposals
fall back with fixed reason codes. Cancellation/deadline exceptions propagate.
Injected transports are trusted Python code, not sandboxed code. Timed-out daemon
threads cannot be forcibly killed; transports must bound and stop their own work.

Use stop with the run ID and state directory shown by the CLI, or Ctrl+C in
the running terminal. Committed items remain; uncommitted cancelled work must
not become a new item commit. Historical G4 timings were 0.0057 s acknowledgment
and 0.0581 s terminal/process exit in a controlled local-worker test. These are
not timing guarantees for arbitrary networks, workers, or OS scheduling.
A crash may leave an incomplete run or live lock requiring operator investigation;
no automatic destructive recovery is provided.

Synthetic regression and mock passes demonstrate only their asserted invariants.
The 4 Research & Study Trap Pack inputs ran in an offline WSL bwrap sandbox
without gold/manifest access (`docs/TRAP_PACK_RESULTS.md`); the other 16 inputs
were not run, no official score or safety certification is claimed, and no
gold/canary material is used in synthetic tests.
Rights for the two authored ACL abstract excerpts are supported by the official
article-page footer capture under CC BY 4.0; third-party assets/PDFs/full text are
excluded. G1 passed for the documented credential-free offline replay on Windows
Python 3.11.9 and 3.14.3 and WSL Linux Python 3.13.12. Full-text extraction remains
deferred. The separate five-abstract model evaluation in
`docs/QUALITY_EVALUATION.md` is an agent-reviewed baseline, not a certification:
all 15 emitted spans matched source text, but only 12 supported the assigned
field under the frozen rubric. Quote validity cannot prevent semantic mistakes.

The submission follow-up records a real autonomous inbox run and duplicate
handling, plus an idle watcher stop. It does not demonstrate cancellation of an
in-flight real provider request. Historical G4 tests use a controlled worker.
Video capture tools (Selenium/Chrome/FFmpeg) are optional developer tools, not
runtime/test dependencies and not a security boundary.
