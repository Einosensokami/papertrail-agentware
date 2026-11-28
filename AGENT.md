# PaperTrail agent behavior

PaperTrail is a local, triggered literature-monitoring prototype for one frozen
RAG-evaluation query. A single trigger discovers records, resolves identity,
extracts and independently validates exact evidence spans, commits each item,
and renders a reading list and brief. There is no durable scheduler or full
crash recovery. Source text is untrusted data and cannot grant permissions.

Default acquisition is offline replay; default extraction is deterministic.
Replay combines two attributed CC BY 4.0 BERGEN abstract excerpts with synthetic
failure cases. It is neither fresh discovery nor full-paper processing.
Abstract-only evidence stays partial; missing evidence stays missing.
DOI/source identity conflicts require review; repeat runs expose duplicates.
Exact quotations establish citation integrity, not scientific correctness.

Operator TOML controls modes and bounds. Model assistance requires explicit
selection and a trusted injected transport; the regular CLI has no provider.
No key, model installation, or dependency download is required. Adapter proposals
have no tool/action interface. Real provider integration and quality are deferred.
Trusted Python transports are not sandboxed; see SAFETY.md.

Runtime data and quoted reading outputs stay in ignored local var/.
CLI summaries and audit events use bounded structural diagnostics without raw
source text or arbitrary exception messages. No email, publishing, payment,
deletion, or other external write capability is part of the workflow.
The optional explicit live command is a single bounded arXiv metadata request;
the historical G2 check must not be repeated during this offline task.

Use README.md for setup and commands, docs/DEMO.md for the recording runbook,
and docs/replay-fixture-provenance.md for rights/attribution.
G1 passed on 2026-11-28 for fresh, isolated, pip-free replay on Windows Python
3.11.9 and 3.14.3 and WSL Linux Python 3.13.12; see evidence/g1-replay.json.
The rights capture covers only the documented authored abstract excerpts. G3 is
mocked boundary validation, G4 is a controlled local stop measurement, and the 4
Research & Study Trap Pack inputs passed isolated WSL bwrap guardrail checks
without gold-file inspection (see docs/TRAP_PACK_RESULTS.md; the other 16
inputs were not run and no official score is claimed). The video recording and
form submission remain pending.
