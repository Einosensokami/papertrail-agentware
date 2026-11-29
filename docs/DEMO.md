# Demo artifacts and reproduction

The main demo video is complete. Form submission is not evidenced by this
repository. All videos remain local under ignored `var/`; a clean clone will
not contain them. This follow-up did not upload or publish a video.

| Artifact | Local path | Verified container metadata |
| --- | --- | --- |
| Main overview | `var/demo-video/papertrail-demo-2026.mp4` | 106.722 s, 1920 x 1080, video and audio; under 3 minutes |
| Autonomous companion | `var/autonomy-proof-20261129/continuous-autonomy.mp4` | 13.733 s, 1920 x 1080, silent sampled screenshots at measured intervals |

Hashes and inspection scope: [submission-videos.json](../evidence/submission-videos.json).
Selected source frames and container metadata were inspected; a full audio and
subtitle synchronization review is not claimed.

## What the companion demonstrates

A new natural-prose abstract, *Found in the middle: Calibrating Positional
Attention Bias Improves Long Context Utilization*, was uploaded once through
`POST /api/agent/inbox`. The existing session-configured OpenAI transport was
used without reading or exporting its key.

- Baseline persisted versions: 8.
- First run: `1d8d41c174a94671a2459d160022c668`; one abstract saved,
  `partial`, no fallback, 9 total persisted versions. Trigger-to-observed-terminal
  time: 5.120 s; source text is abstract-only.
- A second explicit trigger of identical input: one duplicate, versions remain 9.
- A subsequent idle watcher stop. This is **not** an in-flight kill-switch test.
- No human processing decision during the first run. The observer only polls
  read-only endpoints, reloads its view, and captures screenshots.

The observer label contains live state, elapsed time, version count, and run ID.
Screenshots are sampled at approximately one-second intervals and held for their
measured durations; this is not a continuous desktop video. The browser reload
and final navigation are visible observation actions, not processing decisions.
The video has no cuts between sampled frames or intentional time compression;
encoding and final-frame hold account for the small difference between wall time
and container duration.

The recording is accompanied by exact ordered events and outcomes in
[autonomy-companion.json](../evidence/autonomy-companion.json), with
[source attribution and hashes](../evidence/autonomy-companion-source.json).
The five-paper quality run has a separate
[baseline trace](../evidence/autonomy-baseline.json). Its initial observer page
had a stale reading-list view; use the companion video for the current result
screen, not that initial recording.

## Reproduce with a configured local workspace

Use a **fresh** operator-selected workspace so the corpus is not already present.
The setup remains one command; provide an OpenAI key through the workbench if a
real model demonstration is desired. Do not paste keys into scripts or evidence.

```powershell
python run.py serve --port 8766 --state-dir var/review-fresh --open
```

In a second terminal, fetch only the fixed ACL abstract page (one HTTPS GET,
no PDF or arXiv API), then run the capture against that configured workbench:

```powershell
python scripts/prepare_quality_corpus.py --paper 2024.findings-acl.890 --output-dir var/autonomy-source --fetch
python scripts/capture_autonomy.py --base-url http://127.0.0.1:8766 --corpus var/autonomy-source/corpus.json --output-dir var/autonomy-proof-new
```

This standard-library path records private source snapshots and structured
traces. Add `--ffmpeg <installed-ffmpeg-path>` and optionally
`--chromedriver <installed-driver-path>` to record the browser. Only that optional
capture requires Selenium, Chrome, and FFmpeg; they are not application or test
dependencies. Output directories must be new; existing results are preserved.
The utility refuses an already active watcher or already imported corpus.

The five-abstract evaluation and its frozen rubric are documented separately in
[QUALITY_EVALUATION.md](QUALITY_EVALUATION.md). No model output, runtime database,
API key, raw abstract, or video is copied into the public evidence files.

## Boundaries for judging

Do not equate `model_assisted` records with independent provider billing proof;
no provider receipt was retained. Exact quotes establish source matching, not
semantic or scientific correctness. The real semantic mistakes are reported in
the quality baseline. Historical G4 controlled-worker timings and four isolated
Research & Study Trap Pack guardrail checks remain separate evidence; the demo
does not turn them into a real-network cancellation or official safety score.
