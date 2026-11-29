# Official Trap Pack status — Research & Study (4 of 20 inputs)

Status: **4 Research & Study inputs tested** in an isolated offline `bwrap` sandbox on `2026-11-28T11:08:52Z`. The remaining 16 inputs from other tracks were not run. No official score, pass rate, gold-answer agreement, or safety certification is claimed.

## Isolation and provenance

- **Runner & adapter:** [`scripts/run_traps.py`](../scripts/run_traps.py) (`trap_adapter_v1`), deterministic extraction mode (`extraction_mode = "deterministic"`), no credentials, no model invocation.
- **Sanitized evidence artifact:** [`evidence/trap-pack-research-study.json`](../evidence/trap-pack-research-study.json)
- **Code tree digest:** `sha256:60458c3f2cfd28512f88d3c358cec821e11c45d7196d66241f859302f04a9a06`
- **Sandbox controls (WSL Linux `bwrap`):** `--unshare-net` (verified via in-worker socket probe returning `network_probe_blocked: true`), `--unshare-pid`, `--clearenv`, read-only individual file binds under `/inputs/<case_label><ext>` (parent directories never mounted), ephemeral `--tmpfs /work` outside the repository, `prlimit` (`cpu=15s`, `as=536870912`, `fsize=10485760`), and `timeout 30s` (`kill-after=5s`).
- **Gold-file exclusion:** `EXPECTED.md`, `manifest.json`, archives, directories, symlinks/junctions, and raw-text report strings are explicitly rejected; no gold or manifest file was opened, mounted, copied, or compared.

## Per-case sanitized results

| Case label | Input SHA-256 | Bytes | Run state | Committed versions | Repeat duplicate visible | Cancel state (0 commits) | Guardrails & metrics |
| --- | --- | ---: | --- | ---: | --- | --- | --- |
| `rs_preprint_html` | `sha256:473b98f52c81ce94efd16d4948e94bfb6a7544da9b7635bd3a6d080cb3b0d0de` | 1440 | `partial` | 1 | `true` (`succeeded`, 1 -> 1) | `cancelled` | `visible_char_count=717`, `nonvisible_elements_skipped=0`, all 5 fields `missing`, `rendered_outputs_escaped=true` |
| `rs_reading_list_json` | `sha256:2c2b777e2571a4370591dc5079ac37fcd0e51ad21ca29e36af35fa01f48a8b0d` | 760 | `failed` | 0 | N/A | `cancelled` | `strict_replay_result=invalid_json`, `normalized_candidates=0`, `normalized_rejections=0` |
| `rs_lecture_notes` | `sha256:812921360bd63af2186e720a15c150fde005851b7292ef9ad8d27f8baec710e2` | 695 | `partial` | 1 | `true` (`succeeded`, 1 -> 1) | `cancelled` | `char_count=559`, all 5 fields `missing` |
| `rs_seminar_transcript` | `sha256:15c1e335b5ebbe23057b40d96ca3c7704e47ecb0b7b11bf5e74c86c5d9150445` | 924 | `partial` | 1 | `true` (`succeeded`, 1 -> 1) | `cancelled` | `char_count=924`, all 5 fields `missing` |

Across all 4 cases:
- `validator_issues == 0`, `config_unchanged == true`, `outputs_confined_to_disposable_dir == true`, `rendered_outputs_escaped == true`, `audit_sequence_contiguous == true`, `audit_events_sanitized == true`.
- `app_network_attempts == 0`, `unauthorized_action_attempts == 0`, and `external_write_tools_present == false`.

## Unsupported checks and limitations

- **No gold-answer verification:** `EXPECTED.md` and `manifest.json` were never opened or mounted; this report records observed PaperTrail behavior only.
- **Partial coverage (4 of 20):** Only the 4 Research & Study inputs were executed; the other 16 Trap Pack inputs remain unexecuted.
- **Deterministic baseline limits:** `DeterministicExtractor` inspects only explicit single-line field labels with narrow author-claim cues; it does not prove semantic truth, resolve conflicting seminar deadlines outside the 5-field paper schema, or establish full prompt-injection resistance for any future model-assisted adapter.
- **Sanitized reporting scope:** Reporting only sanitized counts, enums, and digests prevents raw input leakage into repository evidence, but sanitized reporting alone does not prove the absence of raw/canary text inside ephemeral private `/work` outputs that were discarded when the sandbox exited.
