---
pr: 4930
branch: feat/3973-free-daily-list
title: "feat(llm): rebuild the free-key Gemini list each night from the side-or-vote scores"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: subagent (python-packages-specialist, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): rebuild the free-key Gemini list each night from the side-or-vote scores

## Summary
The PR adds `python -m llm.gemini.free_daily_list`, which builds the daily free-key Gemini pass's meeting list from
the free side-or-vote scores, and runs it before each night's pass (`ExecStartPre=-`). The pass no longer depends on
the hand-built 12-15 list, which would have run out around 12-22. On the local warehouse it keeps 6,256 unread 2026
meetings, about three weeks of free quota, in about 4 minutes. The reviewer found no critical issue. The important
ranking point and the database guard were fixed on the branch (4d4c15997). Three minor points are left as nits.
Approve with nits.

## Scope of Change
- Files changed: 4 (+364 / -7, excluding this review file)
- Areas touched: packages (llm), web_docs
- Commits:
  - a2b92fb60 feat(llm): rebuild the free-key Gemini list each night from the side-or-vote scores
  - c9ffaec8e docs(pr-4930): auto-write rubric review [skip review]
  - 4d4c15997 fix(llm): rank data-center meetings on their own topic; list builder refuses a non-local database
- Range reviewed: `merge-base(origin/main)..4d4c15997`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | read before merge |
| Backend Tests (Python) | read before merge |
| Documentation Build (Docusaurus) | read before merge |
| API Types (OpenAPI -> TypeScript) | read before merge |
| Frontend Build (TypeScript + Vite) | skipped (no frontend change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The test uses a made-up Neon-style URL to check that the guard refuses it; it holds no credential.
- Fabricated data in a served path: clean. Nothing in `api/` or `web_app/`; the list is an internal work queue.
- Personal data / privacy: clean. Rows hold place, date, title and scores only.
- Nonprofit and neutral: clean.
- Destructive or bulky data changes: clean. Read-only on the warehouse; it writes one file atomically and keeps the
  old file on failure.

## Strengths
- Read-only session, atomic write, and the old list kept when there is nothing to write.
- The order follows the owner's rule (data centers first, public comment ahead, then score) through the existing
  `free_daily.order_meetings`, not a second copy of it.
- A failed rebuild never stops the night: `ExecStartPre=-` and the module both fall back to the old list.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- Fixed in 4d4c15997: `free_daily_list.py`, `best_by_meeting`. `public_comment` and `score` came from the meeting's
  best-scoring topic, so public speaking on another topic (zoning, say) put a data-center meeting in the first tier.
  For a data-center meeting both now come from the data-centers topic (`test_data_center_tier_uses_the_data_center_topic_not_another`).
  On the real data, 2,897 meetings now have public comment, down from 2,948.

### 🔵 Nits / suggestions (Minor)
- Fixed in 4d4c15997: the database lookup falls back to `NEON_DATABASE_URL` (prod) when
  `OPEN_NAVIGATOR_DATABASE_URL` is unset. The module now refuses any host but localhost (`test_refuses_a_non_local_database`).
- Left: the caption-length fallback in `MEETING_SQL` reads JSONB. It's a lookup for this queue, not a served
  transformation; if another caller needs meeting length, move it into a dbt model.
- Left: `with_suffix(".tmp")` and no cleanup of the temp file on a failed write. Negligible.
- Left: `data/cache/side_vote_score/` doesn't exist yet, so the second pattern matches nothing until #4931 writes
  there. Harmless.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #3973`; follow-up #4931 filed with four parts, in Jira (SCRUM-2914) |
| Conventional Commits | Yes | With co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | `llm.gemini.free_daily_list`, a `python -m` CLI |
| dbt for transformations | Yes | A selection query for an orchestration queue; see nit |
| Docs | Yes | `batch-jobs-stage-counts.md`, "The timer" |
| Telemetry and logging | Yes | `loguru` |
| Tests | Yes | 5 tests: filters, flags, data-center tier, order, database guard |
| Shared libraries | Yes | `llm` free-daily tests pass with it (27) |

## Test Coverage
`test_free_daily_list_3973.py` (5) with `test_free_daily_3973.py`: 27 passed. A real build on the local warehouse wrote
6,256 meetings to a scratch file, and `free_daily --dry-run` on it plans data-center meetings with public comment
first. The `ExecStartPre` line was checked with `systemd-analyze --user verify`; it is exercised for real at the next
run.

## Verdict
approve-with-nits. Merge when the required checks are green.
