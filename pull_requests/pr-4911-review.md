---
pr: 4911
branch: fix/4893-this-week-headline-links
title: "fix(this-week): open our pages from edition headlines, never the source site"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(this-week): open our pages from edition headlines, never the source site

## Summary
The weekly edition page linked every headline straight to its source site in a new tab. The PR sends each line through
`storyLink()`. A decision opens `/decisions/:id`, and a meeting opens `/meetings/openpublica/:id` or `/meetings/video/:id`.
A topic's "Hear it in the meeting" opens our meeting page at its second. A line we hold no page for shows plain words, and
an upcoming item keeps a separate link named "View the source". The place paper (`PlacePaper.tsx`, not mounted today)
gets the same treatment, so `lineHref`, which built the off-site links, has no caller left and is removed. The fix works
and is tested. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 6 in `web_app` (+105 / -40), plus this review file
- Areas touched: web_app
- Commits:
  - d9374f48e fix(this-week): open our pages from edition headlines, never the source site (#4893)
  - 83d7af688 fix(this-week): same links in the place paper, whole-second starts, and a source label that fits (#4893)
  - 8b3112425 docs(pr-4911): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | to be read on the latest commit before merge |
| API Types | to be read on the latest commit before merge |
| Backend Tests | skipped (no Python changed) |
| Documentation Build | skipped (no docs changed) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (diff scan and the pre-commit secret hooks).
- Fabricated data in a served path: clean. The PR only routes links and changes link words; it adds no figures.
- Personal data and privacy: clean.
- Nonprofit and neutral: clean. "View the source" and "Hear it in the meeting" are plain, neutral words.
- Destructive or bulky data changes: clean. Frontend only.

## Strengths
- One helper (`storyLink`) now decides the link for the town tiles, the edition page and the place paper.
- Fails closed: no page of ours means no link, never an off-site one.
- The source label was checked against the data: 224 of the 372 upcoming lines in `gold.weekly_edition_item` aren't
  agenda URLs, so "View the source" is used rather than "View the agenda".

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None left. The reviewer's one Important finding (`PlacePaper.tsx` still used `lineHref` with `target="_blank"`) was
verified and fixed in 83d7af688.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/utils/townFront.ts` (`OPEN_PUBLICA_URL`): only `openpublica.com` and `www.openpublica.com` are read from a
  topic line's URL. Any other host gives no link, which fails safe, and all 502,748 Open Publica lines (meetings and topics) in the
  warehouse use `www.openpublica.com`.

Fixed during review: the Open Publica `?t=` is now floored like the video one (a test pins 95.6 → 95). An upcoming line
now says "View the source" instead of "View the agenda". `TopicLine` calls `storyLink` once.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/4893-…`; body says `Closes #4893`; four parts; `Story: READ-3.1` (Jira SCRUM-2894). Contract change noted on the issue with a date. |
| Conventional Commits | ✅ | `fix(this-week): …` with the co-author trailer. |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | ✅ | Topic summaries still go through `highlightSnippet`; nothing changed there. |
| Docs | ✅ | The rule goes into `AGENTS.md` in PR #4915 (#4912). |
| Telemetry and logging | n/a | |
| Tests | ✅ | A render test covers all four line kinds, and it would have failed before (off-site hrefs and `target="_blank"` on every headline). Added `storyLink` topic and upcoming cases and a PlacePaper assertion. |
| Shared libraries | n/a | |

## Test Coverage
Run locally on the branch:
- `npx vitest run` (whole frontend suite): 3,957 passed and 1 failed. The failure was `SiteHeader.test.tsx` timing out at
  5 s under load. It passes alone (7 of 7), and this PR doesn't touch it.
- `npx tsc --noEmit`: clean. `npx vite build`: OK.
- `npx eslint`: no new errors. The 6 `no-useless-escape` errors in `PlacePaper.test.tsx` are already on `main`, in lines
  this PR doesn't change.

## Verdict
approve-with-nits. Nothing has to change before merge. Merge when the required checks are green, and before #4915.
