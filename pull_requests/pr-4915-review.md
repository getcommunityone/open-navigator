---
pr: 4915
branch: docs/4912-tiles-open-our-pages
title: "docs(agents): tiles and headlines open our own pages, never the source site"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: docs(agents): tiles and headlines open our own pages, never the source site

## Summary
The PR adds the owner's rule (2026-12-20) to `AGENTS.md`, "UX: simple first". A tile, card or headline opens our own
page in the same tab, and the source links go on that details page. A record we hold no page for shows plain words, with
the source as a separate link that says what it is. It also brings the town front page's Coming up list into line: the
title is plain words, followed by "View the agenda", "View the meeting notice" or "View the source". The code matches the
rule and is tested. Verdict: approve-with-nits. Merge it after #4911, because the rule's last sentence names that PR's
fix.

## Scope of Change
- Files changed: 4 (`AGENTS.md` and 3 in `web_app`; +34 / -7), plus this review file
- Areas touched: agents, web_app
- Commits:
  - 20189634e docs(agents): tiles and headlines open our own pages, never the source site (#4912)
  - d6c09e385 docs(agents): name every page of ours and what each PR fixed; label roll-up sources (#4912)
  - 7856aa4e4 docs(pr-4915): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | to be read on the latest commit before merge |
| API Types | to be read on the latest commit before merge |
| Backend Tests | skipped (no Python changed) |
| Documentation Build | skipped (no docs changed) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean.
- Personal data and privacy: clean.
- Nonprofit and neutral: clean. The link words are plain and neutral.
- Destructive or bulky data changes: clean.

## Strengths
- The rule names the helpers to use and every page of ours, so the next agent has something concrete to follow.
- Coming up prefers a posted agenda over the notice page and labels each link the way `asUpcomingItem` in
  `api/townUpcomingMeetings.ts` already does.
- A search of `web_app/src` found no other bold headline that opens a new tab once #4911 merges.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None left. The reviewer flagged that the rule's line "broke this until #4890 and #4893" would be false if this PR merged
first, and that it left out the place paper. The rule now names each fix (d6c09e385), and this PR merges after #4911.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/pages/town/TownFrontPage.tsx` (`ComingUp`): the source link opens a new tab with no "opens in a new tab"
  cue. The rest of the site's external links work the same way, so a cue belongs in a site-wide change, not here.

Fixed during review: `/meetings/:id` added to the rule's list of our pages; the roll-up Coming up path says "View the
source" (an edition line can't tell an agenda from a notice), with a test.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `docs/4912-…`; body says `Closes #4912`; four parts; `Story: READ-3.1` (Jira SCRUM-2905). |
| Conventional Commits | ✅ | `docs(agents): …` with the co-author trailer. |
| No fabricated data | ✅ | |
| Agent rules changed | ✅ | This records the owner's own request from 2026-12-20 in the session, so it doesn't wait for a separate "merge". |
| Docs | ✅ | The rule is in `AGENTS.md`, where the owner asked for it. |
| Tests | ✅ | The Coming up test checks the plain title, both labels and the roll-up label. It would have failed before, when the title was the off-site link. |
| Other rows | n/a | |

## Test Coverage
Run locally: `npx vitest run` (whole suite, first commit) gave 3,958 passed and 0 failed. `npx vitest run
src/pages/town/` after the fixes gave 67 passed. `npx tsc --noEmit` and `npx eslint` on the changed files were clean.

## Verdict
approve-with-nits. Merge after #4911 once the required checks are green.
