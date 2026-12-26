---
pr: 5374
branch: feat/5342-first-screen-follow-action
title: "feat(web_app): unified first-screen follow action on Home, National and town pages"
author: owner
reviewed_at: 2026-12-25
reviewer: coordinator (read-only re-review of BASE..HEAD, no subagent)
verdict: approve-with-nits
---

# PR Review: feat(web_app): unified first-screen follow action on Home, National and town pages

## Summary
The PR gives Home (national, no saved town), the saved-town home view and every town page one first-screen subscribe action with one label, "Get weekly updates" (`FOLLOW_UPDATES_LABEL`). The earlier 🔴 finding was that the TownMasthead fallback navigated to `/this-week/:id`. That is fixed. `TownMasthead` now renders a `<Link to={/jurisdiction/<id>#get-weekly}>` (`TownLayout.tsx:139-145`). `TownFollow` reads that hash only on the front page (`TownFollow.tsx:20`). The link therefore opens the address box on the front page from every town tab, including towns with no edition. A one-line helper hint now sits under the HomeHero national button. No blocking issue remains. Three small items are left as nits, and CI could not be read from here. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 7 (+78 / -15, no generated files)
- Areas touched: web_app
- Commits (excluding merges and the bot review commit):
  - b32077ccd fix(web_app): link TownMasthead follow button to #get-weekly on all routes (#5342)
  - 05f0e494f feat(web_app): add unified first-screen follow action on Home, National, and town pages (#5342)
- Range reviewed: `f8a26349b..ca7ce0ee3`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | Not checked: `gh` is not installed in this session. Read them in the PR's Checks tab before merging. |
| `npx tsc --noEmit` | Not run in this review. |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The change adds only a label, a button and a hint, with no numbers.
- Personal data: clean. Nothing is stored or logged. The button only focuses the existing place search box.
- Privacy and data ethics: clean.
- Nonprofit and neutral: clean. The words are plain ("Get weekly updates", "Pick your ZIP or city to subscribe to your town's weekly email"). The change touches no legislation, ballot-measure, candidate, worship or giving content, so the neutral line is not needed.
- Destructive or bulky data changes: clean.

## Strengths
- The previous blocking finding is fixed at the cause. The masthead link reuses `GET_WEEKLY_HASH`, the same target as `PinnedMeetingsButton`, and no longer depends on whether an edition exists.
- The label is one shared constant (`newsletter.ts`), used by HomeHero, HomeYourTown and TownMasthead, so the copy cannot drift between pages.
- The old "Get Our Town Weekly" button in the actions row was removed, not duplicated. `town.test.tsx` still asserts exactly one subscribe action.
- The new button is `min-h-[44px]` and is a real link or button.
- The click handler's selector `[data-testid="home-hero"] input` resolves, because the section carries that test id (`HomeHero.tsx:56`).

## Findings
### 🔴 Blocking (Critical)
None. The earlier blocker (TownMasthead fallback navigating to `/this-week/:id`) is verified fixed. `TownLayout.tsx` no longer contains that path, and a test asserts it stays out.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. `web_app/src/pages/town/TownFrontPage.tsx:688`: the new `<div id="town-follow">` wrapper is not used by any link, hash or script. The real anchor is `#get-weekly`, handled inside `TownFollow`. The only reader is a source-string test. Drop the wrapper and that assertion, or point something at it.
2. `web_app/src/components/home/HomeHero.tsx:72-80`: the national button finds the box with `document.querySelector('[data-testid="home-hero"] input')`, which takes the first `input` in the section. A ref, or a handle exported from `FindMyTown`, would not break if another input is added above it. If the input is missing, the click does nothing and gives no feedback.
3. `web_app/src/components/home/firstScreenFollow.test.tsx`: three of its four tests read source files with `readFileSync` and check for strings. They would pass even if the markup broke. The `TownMasthead` link target is the exact thing that regressed last round, so it deserves a rendered test (`href="/jurisdiction/<id>#get-weekly"` on a town with no edition). `town.test.tsx` covers the label, not the href.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `feat/5342-…` and commits cite #5342. Confirm the PR body has `Closes #5342`, and that the issue's four parts and Jira story line are filled. The PR conventions check will say. |
| Conventional Commits | Pass | `feat(web_app)` and `fix(web_app)`. |
| No fabricated data | Pass | |
| New Python in `packages/` | N/A | |
| Scope label matches filter | N/A | |
| Plain words up front | Pass | The hint is short and plain. |
| Tiles open our own pages | Pass | The masthead action stays on our own site. |
| Docs | Not checked | A visible label and action changed. If a governed page names "Get Our Town Weekly" for the button, update it, or say none does. |
| Telemetry and logging | N/A | |
| Tests | Pass with nit 3 | The label, button presence and shared constant are tested. |

## Test Coverage
- `town.test.tsx` was updated to the new label and still asserts a single subscribe action, with and without a weekly edition.
- `firstScreenFollow.test.tsx` covers the exported label, HomeHero's rendered button and hint, and (by source text) HomeYourTown's label and TownMasthead's link and anchor.
- Nothing was run here. AGENTS.md sends full suites to GitHub. Before merging, run `npx vitest run web_app/src/components/home/firstScreenFollow.test.tsx web_app/src/pages/town/town.test.tsx` and `npx tsc --noEmit`, or read their result in CI.

## Verdict
approve-with-nits. No blocking finding remains, and the TownMasthead fix is verified in code. Before the squash-merge, the required checks must be green on `ca7ce0ee3`. Nits 1–3 can be fixed here or left.

---

🤖 Generated with [Claude Code](https://claude.com/claude-code)
