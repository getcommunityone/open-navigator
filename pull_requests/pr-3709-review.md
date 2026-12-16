---
pr: 3709
branch: fix/3257-pass1-dropout-check
title: "fix(llm): find Pass 1 dropouts against the reference transcript and retry them once"
author: claude (cloud worker 3)
reviewed_at: 2026-12-15
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(llm): find Pass 1 dropouts against the reference transcript and retry them once

## Summary
Adds the Pass 1 dropout check from #3257 to `llm.gemini.audio_extract transcribe`: `find_dropouts` (the contract's
signature, plus an optional `turn_ends`), a reference read from the timed transcript segments, one retry slice per
dropout merged by time, and the report keys `dropouts_found`, `dropouts_filled`, `dropouts_left`. A stretch still empty
keeps `complete` false. The reviewer found nothing that lets a paid run pass `--cap-usd`; its three should-fix findings
were fixed in 37fcce3 (see below). The paid re-run of Huntsville and Birmingham stays on the issue for the owner, so the
PR says `Refs #3257`. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 (packages/llm source, two conftests, tests, one doc)
- Areas touched: packages, web_docs
- Commits:
  - 7e68ddf fix(llm): find Pass 1 dropouts against the reference transcript and retry them once
  - 37fcce3 fix(llm): measure dropouts when a run stops early, read short retries' times, restitch them
- Range reviewed: `origin/main..37fcce3`

## CI Status
| Check | Status |
|---|---|
| Backend Tests, Frontend Build, Documentation Build, API Types | see the PR's checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (no served path touched).
- Personal data: clean.
- Destructive data changes: clean (no table changes; reads `gold.event_documents` read-only).

## Strengths
- Retry slices go through the same cap reservation, pending file and `spent_on_disk` accounting as main slices.
- Retry files are tagged `dropout<start>to<end>`, which `saved_slice` for a main slice never matches (tested).
- A recess (silent reference) never triggers a retry; no reference is reported, not guessed.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
All three fixed in 37fcce3, each with a test:
1. A `break` on the last main slice (cap, refused slice past the end, over worst case) skipped the check silently. Now the
   dropouts are measured with no retry and land in `dropouts_left`.
2. A short retry near the start could read clip times as video times (`slice_time_base` margin). Retries now decide with
   no margin.
3. `restitch` dropped retry replies. It now reads them with the run report and sorts by time.
### 🔵 Nits / suggestions (Minor)
- `[Music]` / `(applause)` cues counted as speech: fixed in 37fcce3.
- A refused retry slice can log "the video ended" via `video_ended_before`; the stretch still lands in `dropouts_left`.
- `stopped_at_cap_before_second` names the retry's start when the cap stops a retry.
- `dropout_reference` reads `gold.event_documents` as the existing `load_caption_cues` does, not `public`.
- `dropout_check` says "skipped: no reference transcript" also when the warehouse read failed (the cause is logged).
- The Batch API path (`audio_batch`) doesn't run the check; said in the doc.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/3257-...`, `Refs #3257` (paid re-run left to the owner) |
| Conventional Commits | Yes | co-author trailers present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | |
| Docs | Yes | `meeting-reading-tables.md`, new section |
| Telemetry and logging | Yes | loguru |
| Tests | Yes | dropped stretch, still-empty stretch, recess, no reference, early stop, time base, restitch |
| Shared libraries | Yes | `pytest packages/llm`: same 7 unrelated failures as `main` in the cloud container |
| GPU and paid compute | Yes | no paid run made; the issue's re-run needs the owner's yes |

## Test Coverage
`test_audio_extract.py` (47 tests), `test_openpublica_audio.py`, `test_audio_batch.py`, `test_audio_extract_failures_3412.py`
pass locally. `ruff check` clean.

## Verdict
approve-with-nits. Nothing blocking; the nits above need no follow-up issue.
