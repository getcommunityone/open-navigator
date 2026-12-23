---
pr: 5134
branch: fix/5131-your-town-nav-consistency
title: "fix(town): make Your Town navigation, labels, tabs, and Coming up cards consistent"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: frontend-specialist subagent (read-only) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(town): make Your Town navigation, labels, tabs, and Coming up cards consistent

## Summary
The PR makes five changes to the town pages. The town masthead, document title and loading title now say "Your Town", which
matches the header (#4213). The newsletter button is "Get Our Town Weekly" on both Home and the town pages. Town pages
(`/jurisdiction/*`, `/this-week/*`) keep the National side of the header pill, which opens Home's national view with the
town carried in the URL. The floating Back button no longer shows on a town's front page. The town section tabs wrap onto
visible rows on a phone instead of hiding six of nine behind arrows, and the duplicate "Local events" button under the
Events tab is gone. "Coming up" cards use a date tile instead of the same chamber photo on every card, as item D of the
target sitemap requires. I traced each change and it works. The full frontend suite passes. Nothing is removed that a
reader needs: the events badge only appeared when the Events tab already showed, since `townTabs` hides that tab when a
town has no events. The verdict is **approve-with-nits**. I fixed one doc finding on the branch.

## Scope of Change
- Files changed: 15 (+129 / -150, excluding this review file)
- Areas touched: web_app, web_docs
- Commits:
  - eb3fb2422 fix(town): make Your Town navigation, labels, tabs, and Coming up cards consistent (#5131)
  - e89838214 docs(pr-5134): auto-write rubric review [skip review]
  - (this review) docs(pr-5134): independent review; keep owner's #4213 decision text, add dated #5131 line
- Range reviewed: `9c3f53252..e89838214`, plus the review commit

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass (on e89838214) |
| Documentation Build (Docusaurus) | pass (on e89838214) |
| API Types (OpenAPI -> TypeScript) | pass (on e89838214) |
| Backend Tests (Python) | skipped (no Python changed) |
| PR conventions (linked issue) | pass |
| Trusted author | pass |
| CodeQL / Analyze | pass |
| Docker Build Test | skipped (not required) |

The review commit starts a new CI run on the new head. Merge waits for that run.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens or credentialed URLs in the diff.
- **Fabricated data:** clean. The date tile is built from each meeting's real `date`, and a date that won't parse shows `—`
  with no invented month or day. `example.gov` appears only in test fixtures.
- **Personal data:** clean. Nothing new is stored or logged.
- **Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean. The labels changed are navigation words only, with no loaded language.
- **Destructive or bulky data changes:** clean.

## Strengths
- **The National round trip works.** A tap goes to `/?state=AL&city=X&scope=national`. `HomeV9` reads `scope=national` and
  shows the national view. The place side's `searchForScope` deletes only `scope`, so one tap brings the town back.
  `setBack` covers a reader with nothing saved, and browser Back returns to the town page.
- **Every phone tab can be seen.** The town tabs are plain wrapping links with no hidden arrow buttons, and `aria-current`
  and the `nav` label are kept.
- **Hubs stay consistent.** The town front page is now a hub, and its section pages (`/jurisdiction/:id/meetings`, already
  tested) still have Close.
- **The owner's navigation decisions hold.** Item D (Top stories + Coming up, no repeated placeholder) is met, and items A
  to C and E to G are untouched.
- **The governed docs change in the same PR.** That covers the site-navigation title table and pill table, and the Close
  and sideways-strip notes.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed on this branch: `web_docs/docs/development/top-navigation-decision.md` (line ~55).**
  - The PR rewrote the owner's dated decision bullet (#4213, 2026-12-16) to say "extended #5131" and folded the
    agent's wording into the owner's record.
  - Verified by `git diff 9c3f53252 -- <file>`.
  - Fix applied: the owner's original text is restored word for word, with a separate dated sub-line saying #5131 applied
    it and that it is not a new owner decision.
- **Phone tab touch targets are smaller: `web_app/src/pages/town/TownLayout.tsx:111`.**
  - Below `sm`, each tab is `px-2.5 py-2 text-sm`, which is about 36 px tall. The old tabs were `py-3`, about 46 px.
  - That passes WCAG 2.2 AA (24 px) but is below the 44 px used elsewhere on the site (for example `min-h-[44px]` in
    `HomeYourTown`).
  - This is left for the UX lane, because a taller tab adds height to every wrapped row.

### 🔵 Nits / suggestions (Minor)
- **`HeaderPlaceScope.tsx:29-33`.** The new branch on a town page (`setBack` plus navigating to Home national) has no click
  test. The pure helper `nationalPathFromTown` is tested in `headerPlacePhone.test.ts`, and the toggle's render is tested
  in `HeaderPlaceScope.test.tsx`.
- **`HomeYourTown.tsx:76,86`.** "Open Your Town" and "Get Our Town Weekly" no longer name the town. The town's name is the
  block's heading just above, so this is minor.
- **`/this-week/*`.** This page takes the same `pagePlace` path, which `headerPlacePhone.test.ts` covers, but no render
  test exercises it on its own.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/5131-…`, `Closes #5131`. The issue has all four parts and its Jira line (SCRUM-2998 under CORE-4.2) |
| Conventional Commits | Yes | |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | Yes | The National tap carries state and city in the URL, so the label and the page move together |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | Three governed pages updated; the owner-record edit was corrected in this review |
| Telemetry and logging | n/a | |
| Tests | Yes | Updated tests in town, HomeYourTown, pageClose, headerPlacePhone and HeaderPlaceScope would fail on the old code |
| Shared libraries | n/a | |

## Test Coverage
I ran these locally in the PR worktree:
- `npx tsc --noEmit`: passed.
- `npx eslint` on the 7 changed source files: clean.
- `npx vitest run` on the related suites (town, home, place, header place, pageClose, noAllCaps, drillSetsPlace): 66 files,
  702 tests passed.
- `npx vitest run` on the full frontend suite: 511 files, 4,030 tests passed.

No Python or dbt was touched, so I ran no pytest and no `dbt ls`.

## Verdict
**approve-with-nits.** Nothing is blocking. I corrected the edit to the owner's decision record on the branch. The phone
tab touch target and the missing click test are left as follow-up polish for the UX lane.
