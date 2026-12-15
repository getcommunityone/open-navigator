---
pr: 3813
branch: feat/2457-stance-reason-line
title: "feat(data-centers): show why a named speaker is read as for or against"
author: cloud worker 6 (Claude Code)
reviewed_at: 2026-12-15
reviewer: read-only general-purpose subagent, verified by the coordinator
verdict: approve-with-nits
---

# PR Review: feat(data-centers): show why a named speaker is read as for or against

## Summary
Part 1 of #2457 (`Refs #2457`). A data-center mention passage that is already named from one counted public comment now
also serves that speaker's side (`speaker_stance`) and the comment's verbatim `stance_evidence`, and `QuoteCard` shows
"Against, because: “…”" under the side chip on the story maps. The words are the same quote that tied the passage to the
speaker (`data_center_public_comment.quote` = `public_comment.stance_evidence`), so nothing is paraphrased or invented.
Tests cover the API shape (present, side-without-words, disagreeing/unknown/bogus/missing columns, unattributed) and
every card case. No blocking findings; approve with nits.

## Scope of Change
- Files changed: 9 (excluding the generated `api.types.ts`)
- Areas touched: api, web_app, web_docs
- Commits: e84ef96 feat(data-centers): show why a named speaker is read as for or against; plus this review and a docstring fix
- Range reviewed: `origin/main...feat/2457-stance-reason-line`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | queued at review time; merge waits for green |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Side and words come only from the record; no fallback text. Missing → no line.
- Personal data / privacy: clean. Names still pass through `first_l()`; the evidence is the speaker's own public words,
  already inside the served excerpt. No minors' data added.
- Destructive data changes: none (no dbt or warehouse changes).

## Strengths
- Side and words come from the same rows; a speaker whose matched comments disagree gets neither.
- An older serving copy without the columns degrades to null, not an error.
- One component (`StanceReason`) for every layout; React-escaped text, no `dangerouslySetInnerHTML`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/stance/QuoteCard.tsx` (`media-meta-quote` branch): that layout never draws the side chip, so
  the reason line would show there without a chip. No caller passes `stanceEvidence` with that layout today, and the
  line names the side in words. Verified by reading the branch. If the home map later passes it, add the chip there too.
- `_mention_extras` docstring didn't list the new fields: fixed in this PR.
- `.qcard-reason` colours are fixed hexes; the card has no dark theme (checked `QuoteCard.css`), so nothing to match.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/2457-…`, `Refs #2457` (part of a larger issue); issue has the four parts |
| Conventional Commits | Yes | co-author trailer present |
| No fabricated data | Yes | see scans |
| New Python in `packages/` | n/a | |
| dbt for transformations | Yes | no SQL logic moved into Python; API reads `public` marts |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter | n/a | no scope change |
| Match evidence on filtered tiles | Yes | the excerpt is unchanged; the reason line is extra record text |
| Docs | Yes | dated paragraph in `web_docs/docs/guides/data-stories.md` |
| Telemetry and logging | Yes | existing spans and loguru warnings cover the lookup |
| Tests | Yes | new tests fail without the change (API side/words test, card and util tests) |

## Test Coverage
- `pytest tests/test_api_data_center_meeting_mentions.py`: 33 passed (Python 3.11, CI's requirements).
- `vitest` QuoteCard + quoteCardUtils: 66 passed. `npx tsc --noEmit` clean after `npm run gen:api`.
- `ruff check` on the changed files: 12 findings, all on lines this PR doesn't touch (pre-existing).
- Not run: the SQL against a real Postgres (no warehouse here); the tests check the query text and the row handling.

## Verdict
approve-with-nits: merge once the required checks are green.
