---
pr: 5122
branch: feat/4333-animal-board-captions-first
title: "feat(captions): fetch animal shelter and animal control board meetings first (#4333)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: coordinator
head_sha: 50bc3587bbeb1fe02197b1f33eede708733af0e5
verdict: approve-with-nits
---

# PR Review: feat(captions): fetch animal shelter and animal control board meetings first (#4333)

## Summary
Adds an ORDER BY term so never-attempted videos whose title names an animal shelter, control or humane body and a meeting word sort ahead of the general captions queue, in every state. Promo and adoptable clips are excluded. The query was run against the local warehouse and an animal shelter committee meeting appears in the top rows. The 12 untranscribed 2026 animal board videos were also fetched (12 of 12). Approve with nits. The PR says `Refs #4333` because the Animal shelters topic page line is not verified.

## Scope of Change
- Files changed: 2 (+36 / -0)
- Areas touched: packages (scrapers)
- Commits: 50bc3587b feat(captions): fetch animal shelter and animal control board meetings first (#4333)
- Range reviewed: `origin/main..50bc3587b`

## CI Status
| Check | Status |
|---|---|
| PR conventions, CodeQL, Trusted author | pass |
| Frontend Build, Documentation Build | skipping (no files in those areas) |
| Backend Tests, API Types | pending when written; merge waits for green |

## Scans
- Secrets: clean. Fabricated data: clean (no served path). Personal data: clean. Destructive changes: clean.

## Strengths
- Whole-word match, so "pet" or "TMAS" can't match inside other words; test covers it.
- Never-attempted still sorts first; retries still go last.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- `backfill_transcripts.py` (ANIMAL_BOARD_TITLE_RE): "council" plus "animal" also matches a general council meeting whose title mentions an animal ordinance. Harmless for ordering; tighten later if it crowds the queue.
- The long-running per-place job (`backfill_jurisdiction_transcripts.py`) is not changed; it runs by place, not by this queue.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4333-...`, `Refs #4333`, issue has the four parts |
| Conventional Commits | Yes | Co-author trailer present |
| New Python in `packages/` | Yes | |
| Tests | Yes | ordering and whole-word tests |
| Docs | n/a | no contract change |

## Test Coverage
`pytest` on the three backfill test files: 17 passed. `ruff` shows 33 findings, all on lines this PR didn't touch.

## Verdict
approve-with-nits. Nothing must change first.
