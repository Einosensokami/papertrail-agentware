# Natural-abstract extraction baseline — 2026-11-29

Five unlabelled English abstracts were evaluated using the implemented
`gpt-4o-mini` transport in the already configured local workbench. All five used
model-assisted extraction without fallback and ended honestly `partial` because
their evidence is abstract-only. The deterministic extractor was run separately
on exactly the same cached text, without network access.

This is a small **agent-reviewed baseline**, not an independently human-labelled,
blinded, representative benchmark. No researcher time savings were measured.

## Sample and provenance

The fixed sample comprises [BERGEN](https://aclanthology.org/2024.findings-emnlp.449/),
[RAGAs](https://aclanthology.org/2024.eacl-demo.16/),
[ARES](https://aclanthology.org/2024.naacl-long.20/),
[RAGTruth](https://aclanthology.org/2024.acl-long.585/), and
[Lost in the Middle](https://aclanthology.org/2024.tacl-1.9/).
These related papers were selected before extraction for contrasting abstract
content, not by model success. BERGEN is also the source of the much shorter
existing replay excerpt, so this is not an entirely unseen sample.

The preparation utility made five bounded HTTPS page GETs to ACL Anthology,
without PDFs or another arXiv API request. Author prose was not rewritten or
given `Research question:` / `Method:` labels. HTML headings were removed,
entities decoded, and whitespace collapsed. Private HTML, abstracts, and model
quotes remain under ignored `var/quality-eval/`.

Article pages state CC BY 4.0 applicability for post-2016 materials. Author
attribution, URLs, modifications, and both HTML/abstract hashes are retained in
[quality-baseline.json](../evidence/quality-baseline.json). The evidence contains
no full abstract or quote and does not relicense third-party material as MIT.

## Frozen criteria and semantic review

[reference.json](../fixtures/quality/reference.json) defines field criteria and
expected presence **before** the model run. Its SHA-256 was captured before the
trigger and checked after completion. It is an original evaluation reference,
unrelated to official Trap Pack gold files. No official gold file was accessed.

An explicit objective can support `research_question`; a concrete evaluation
task can support `data` even without a named dataset. `results` requires an
observed outcome, not a planned analysis. `limitations` requires a constraint of
the study or proposed method, not just background problems or the central
finding about models being evaluated. These choices involve judgment and should
be reviewed by a human before stronger quality claims are made.

After extraction, the agent reviewed each emitted field against those criteria.
[baseline-review.json](../fixtures/quality/baseline-review.json) records all 15
judgments and reasons. Missing fields are checked against expected presence.
The [scoring utility](../scripts/evaluate_quality.py) separately re-runs
`EvidenceValidator` on reconstructed source documents and captured spans.

## Results

| Measure | Deterministic rules | Model-assisted |
| --- | ---: | ---: |
| Papers / field decisions | 5 / 25 | 5 / 25 |
| Reference fields with explicit support | 17 | 17 |
| Emitted supported fields | 0 | 15 |
| Exact source-matching spans | 0 / 0; no match-rate claim | 15 / 15 |
| Semantically correct supported fields | 0 | 12 |
| Semantic precision | Undefined; no emitted fields | 12 / 15 = 80.0% |
| Semantic recall | 0 / 17 = 0% | 12 / 17 = 70.6% |
| Correct field decisions, including correct absence | 8 / 25 = 32% | 18 / 25 = 72% |

The model emitted three incorrect or insufficiently specific field assignments:
BERGEN's `data` quote omits the concrete QA setting, its `results` quote describes
analysis rather than a finding, and Lost in the Middle's `limitations` quote
repeats its central result under this rubric. Four expected-present fields were
left missing; the weak BERGEN data quote is an additional failure to recover a
correct supported field. All of these quotations still passed exact matching.

The deterministic baseline abstained on all natural-prose fields, consistent
with its documented narrow label matching. This establishes its scope limit,
not a useful natural-language extraction result. None of the five references
contains a positive study-limitations example under this rubric, so **limitations
recall cannot be measured**. There is one model run, no confidence interval,
no multilingual assessment, and no full-paper or repeated-run benchmark.

## Autonomous workflow evidence

The same five-paper run took 17.164 s from trigger to observed completion, with
zero human processing actions. Its trace is
[autonomy-baseline.json](../evidence/autonomy-baseline.json), run
`c09f530a5ea34981b27415f95f55070b`. A second trigger yielded five duplicates and
no version increase. A separate new-abstract companion recording demonstrates
the fresh-input flow with the current result screen; see [DEMO.md](DEMO.md).

These are observations through the actual configured provider path. Provider
response IDs or billing receipts were not retained, so database mode labels
alone should not be represented as independently verifiable provider receipts.

## Reproduction

Prepare the fixed sample (five HTTPS GETs if the cache is missing):

```powershell
python scripts/prepare_quality_corpus.py --fetch
```

Run a fresh workbench, configure a key in its UI, and capture its autonomous run
as described in [DEMO.md](DEMO.md), using the default five-paper corpus:

```powershell
python scripts/capture_autonomy.py --base-url http://127.0.0.1:8766 --output-dir var/quality-eval/capture-new
```

A new model run needs its **own semantic review**, covering every emitted field;
do not reuse baseline judgments for different output. The evaluator checks run
ID, frozen reference hash, corpus hash, exact span validation, and review
coverage. To recompute the recorded baseline locally without network access:

```powershell
python scripts/evaluate_quality.py --capture-dir var/quality-eval/capture-20261129
```

On a clean clone, the private capture is absent. Public counts, judgments,
hashes, provenance, and rubric remain inspectable; regenerating model output
requires the operator's own configured provider and a new semantic review.
