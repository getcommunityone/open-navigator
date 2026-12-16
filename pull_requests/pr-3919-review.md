---
pr: 3919
branch: feat/3396-slice-speaker-context
title: "feat(llm): earlier slices' speakers in each slice's Pass 1 prompt (#3396)"
author: claude (cloud worker 6)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): earlier slices' speakers in each slice's Pass 1 prompt (#3396)

## Summary
This is the second slice of #3396. `speaker_stitch.earlier_speakers` turns the turn lines read so far into a short text list (slice label, role, name heard, the first words of the last turn). `transcribe_prompt` appends it from the second slice on. Labels stay slice-local, and the existing stitch joins them by name, so every merge still follows the stitch's conservative rules. The batch path and the first slice's prompt are unchanged, and the existing tests that pin them still pass. Nothing reads audio. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 (code, tests, one docs page)
- Areas touched: packages (llm), web_docs
- Commits: dcae050c32b7 feat(llm): earlier slices' speakers in each slice's Pass 1 prompt (#3396)
- Range reviewed: `f9804fab5446..dcae050c32b7`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time (see the PR checks) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. No served path is touched. The names and numbers in the tests are made-up fixtures.
- Personal data / privacy: clean. The list sends Gemini back only what Gemini itself wrote for the same meeting in an earlier slice. It goes to no table, API or page. No voice embedding or voiceprint is involved (AGENTS.md "Voice fingerprints: public officials only").
- Destructive or bulky data changes: clean.

## Strengths
- The prompt's version is now explicit (`transcribe-v2`) and recorded per run, as AGENTS.md "Context for models and agents" asks.
- The list is bounded: at most 30 speakers and 12 words each, so the prompt and its worst-case cost bound (prompt bytes) stay small.
- The integration test checks the second slice's real request body, not only the helper.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `speaker_stitch.earlier_speakers` keeps the last *named* name for a label, not every name heard. If one slice label was called two different names, only the later one reaches the prompt. The stitch still sees every name, so no merge depends on this.
- How much the list improves label merging can only be measured on a real meeting (j4_vXWmIF2o), which needs a paid or saved run. It is on the issue's remaining checklist.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch `<type>/<issue>-<slug>` | Yes | #3396, `feat/3396-slice-speaker-context`. `Refs`, because this is one slice |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `llm.gemini.speaker_stitch` |
| dbt for transformations | n/a | |
| Docs | Yes | `web_docs/docs/development/meeting-reading-tables.md` |
| Telemetry and logging | n/a | No new logging |
| Tests | Yes | 4 unit tests, plus one integration assertion that would fail before the change |
| Shared libraries | Yes | I ran `packages/llm` before and after the change: the same 38 failures come from dependencies missing in the minimal venv (pandas and others), and 4 more tests pass after it |

## Test Coverage
New: `test_speaker_stitch_3396.py` (row format and the `|` escape, the most-recent cap and its ordering, empty and junk input, the prompt grows only when a list is passed). Changed: `test_openpublica_audio.py` now checks the second slice's prompt and `transcribe_prompt_version`. I ran these locally together with `test_audio_batch.py` and `test_audio_extract_failures_3412.py` (107 passed). `ruff check` is clean.

## Verdict
approve-with-nits: ready to merge once the required checks are green.
