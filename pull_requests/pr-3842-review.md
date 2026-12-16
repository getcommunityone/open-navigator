---
pr: 3842
branch: feat/3413-openpublica-thin-text
title: "feat(llm): leave out or hand to Gemini an OpenPublica meeting whose text is thin"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: general-purpose subagent (read-only) + cloud worker 5
verdict: approve-with-nits
---

# PR Review: feat(llm): leave out or hand to Gemini an OpenPublica meeting whose text is thin

## Summary
First part of #3413 (Refs). Adds `words_per_minute` and `thin_text` to `llm.openpublica.turns`. A thin meeting gets no turn file and no Haiku call. In `audio_extract batch --transcripts-from openpublica` it goes to Gemini under `--allow-gemini`, carrying `fallback_reason`, `words_per_minute` and `min_words_per_minute`; otherwise it is recorded as `skipped_openpublica_text_thin`. The floor is a provisional 60 words a minute until the both-source measurement is done; the PR body and the doc both say so. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: packages/llm (src, tests), web_docs
- Range reviewed: `origin/main...feat/3413-openpublica-thin-text`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none served. Test segments are arithmetic stand-ins in tests only.
- Personal data: none added.
- Destructive data changes: none. No run, no paid call, no warehouse write.

## Verified
- The fallback path (`m = {**m, **fallback}; row = None`) reaches the Gemini section and does not hit the "no OpenPublica speaker segments" skip. A `run_batch` test now drives both branches.
- No paid call for a thin meeting: `thin_text` runs before `build_meeting`, so there is no Haiku role call.
- `--min-openpublica-wpm` defaults to the module floor, and 0 turns the check off.
- `skipped_openpublica_text_thin` is not a finished status, so a later run with `--allow-gemini` picks the meeting up again.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
- Fixed in this PR: there was no test driving `run_batch`. Two now do, one per branch.

### Nits
- The rate is measured over the segments' own span, as the issue's contract says. Captions that stop partway through a meeting still score as full; comparing against `m["minutes"]` would catch that.
- The 60 words-a-minute floor is provisional until the both-source measurement is recorded in `meeting-reading-tables.md`. That remains on the issue.

## Local checks
- `pytest packages/llm/tests/test_openpublica_thin_text_3413.py`: 8 passed. Every llm test that imports `audio_extract` passes.
- `ruff check`: clean.
