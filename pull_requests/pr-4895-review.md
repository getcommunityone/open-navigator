---
pr: 4895
branch: fix/4890-story-tile-openpublica-link
title: "fix(town): open our meeting page from Open Publica story tiles, never off-site"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(town): open our meeting page from Open Publica story tiles, never off-site

## Summary
On a town's front page, Top stories tiles for Open Publica meetings (Seattle's) opened openpublica.com in a new tab,
because `storyLink()` sent a meeting to our page only for a YouTube recording. The PR routes every tile through the
shared `meetingPageHref()` (#3069). An Open Publica meeting now opens `/meetings/openpublica/<id>`, a YouTube meeting
`/meetings/video/<id>` and a decision `/decisions/<id>`, all in the same tab. A tile we hold no page for (a Granicus clip)
shows its title without a link. `/meetings/openpublica/:id` already carries the source links (`OpenPublicaMeeting.tsx`),
so the source stays one click away on the details page. The fix works and is tested. The verdict is approve-with-nits:
two small test gaps and one pre-existing de-duplication limit, none blocking.

## Scope of Change
- Files changed: 5 in `web_app`, plus this review file
- Areas touched: web_app
- Commits:
  - 2b5d29938 fix(town): open our meeting page from Open Publica story tiles, never off-site (#4890)
  - b31769bac fix(town): zoom only story tiles that link, and test the tile's link (#4890)
  - 2bdd64e29 test(town): match the banner hover test to linked story cards (#4890)
  - 33b0e039e docs(pr-4895): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | failed on d86e597f0: `PlacePhotoHeader.test.tsx` pinned the old `.story-card:hover` selector. Fixed in 2bdd64e29; re-run pending |
| Documentation Build | skipped (no docs changed) |
| Backend Tests | skipped (no Python changed) |
| API Types | passed on d86e597f0 |
| Trusted author | passed |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (diff scan and the pre-commit secret hooks).
- Fabricated data in a served path: clean. No numbers are added; the change only routes links.
- Personal data and privacy: clean. No personal data is read, stored or shown.
- Nonprofit and neutral: clean. No wording about measures, candidates, places of worship or giving is changed.
- Destructive or bulky data changes: clean. Frontend files only; no data, SQL or cache changes.

## Strengths
- Reuses the one helper that already decides where a meeting headline goes (`lib/meetingHref.ts`, #3069) instead of
  adding a second rule.
- Only an `openpublica:` `source_id` is passed as `videoId`, so a meeting key that happens to be 11 characters can't
  become a false YouTube link.
- Fails closed: a line with no page of ours gets no link, never an off-site one.
- A card with no link no longer zooms on hover, so it doesn't look clickable (added after the first review pass).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/pages/town/town.test.tsx` (the `storyLink` test): no case pins that a `topic` or `upcoming` line returns
  `null`. Verified by reading the code: `storyLink` returns `null` for any kind other than `decision` and `meeting`,
  and `topStories` only feeds decisions and meetings to the cards. Fix: add one `source_kind: 'topic'` assertion.
- `web_app/src/utils/townFront.ts` (`topStories`): de-duplication between a decision and its meeting uses
  `videoIdOf()`, which reads YouTube URLs only, so an Open Publica meeting is never dropped as a repeat of its own
  decision. This was already the case before the PR and is outside its scope.

Fixed during review (were nits): a hover zoom on cards with no link, a stale comment on the picture credit, and no render
test for the tile's link. Commit b31769bac.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/4890-…`; body says `Closes #4890`; the issue has all four parts and `Story: READ-3.1` (Jira SCRUM-2891). Follow-up #4893 logged for the `/this-week` page. |
| Conventional Commits | ✅ | Both commits are `fix(town): …` with the co-author trailer. |
| No fabricated data | ✅ | Scan clean. |
| New Python in `packages/` | n/a | No Python. |
| dbt for transformations | n/a | No data change. |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | n/a | Labels and filters unchanged. |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | No behaviour a governed doc describes changes; the rule it follows is already in `lib/meetingHref.ts` (#3069). |
| Telemetry and logging | n/a | |
| Tests | ✅ | `storyLink` unit cases for decision, YouTube, Open Publica, Granicus and a plain URL, plus a render test. The render test would have failed before the fix (the old title had `target="_blank"` and the openpublica.com link). |
| Shared libraries | n/a | No change in `packages/`. |

## Test Coverage
Run locally on the branch after merging `main`:
- `npx vitest run` (whole frontend suite, after 2bdd64e29): 3,956 passed, 1 failed. The failure was
  `ChartFrame.test.tsx` ("the county map keeps its title and key…"), which this PR doesn't touch. It passes when run
  alone (17 of 17 with `PlacePhotoHeader.test.tsx`) and passed in CI, so it is load-related, not caused by this change.
- `npx vitest run src/pages/town/ src/components/place/`: 106 passed, 0 failed.
- `npx tsc --noEmit`: clean.
- `npx vite build` (to a scratch folder): OK.
- `npx eslint` on the changed files: clean.

Not run: a visual check of the Seattle page in a browser.

## Verdict
approve-with-nits. Nothing has to change before merge. Merge once the required checks are green on the latest commit.
