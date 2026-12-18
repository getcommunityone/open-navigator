---
pr: 4580
branch: fix/4576-town-weekly-coming-up-header
title: "fix(town): Our Town Weekly and town pages show fresh Coming up, no empty sections, and the page's town in the header (#4576)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: subagent (general-purpose, frontend brief) and coordinator (Claude Code cloud session)
verdict: approve-with-nits
---

# PR Review: fix(town): Our Town Weekly and town pages show fresh Coming up, no empty sections, and the page's town in the header (#4576)

## Summary

Our Town Weekly and the town pages now read Coming up from the upcoming-meetings source (with time, "Time not posted"
and room), hide empty sections, show one subscribe action in the masthead, keep the ZIP/city box on `/your-town`, and
name the page's town in the header. The first review found one "Done when" line not met: the header worked out the page's
town but the visible place control (`HeaderPlaceScope`) never received it, so readers still saw "Find your town" or their
saved town over another town's page. That is fixed on this branch with tests that render the real control. The branch
was behind `main` with a conflict in `YourTown.tsx`, resolved by keeping `asTownSection` from `main` and dropping the
now-unused `OPEN_FIND_TOWN_EVENT` import. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 33 (+630 / -137, excluding this review file)
- Areas touched: web_app, web_docs
- Commits:
  - 06a1de4 fix(town): Our Town Weekly and town pages show fresh Coming up, no empty sections, and the page's town in the header (#4576)
  - 74d66e3 Merge remote-tracking branch 'origin/main' (conflict in `web_app/src/pages/town/YourTown.tsx` resolved)
  - fix(town): the header's visible place control names the town page's own town (#4576)
- Range reviewed: `origin/main..fix/4576-town-weekly-coming-up-header`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | did not run on 06a1de4 (merge conflict); re-run on the new head |
| Documentation Build | re-run on the new head |
| Backend Tests | re-run on the new head |
| API Types | re-run on the new head |
| PR conventions | re-run on the new head |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. "Time not posted" is a stated absence, not a value.
- Personal data / privacy: clean. `FindMyTown` is reused unchanged and takes no street address.
- Nonprofit and neutral: clean. Ballot rows ("pick a state", "No ballot measures ahead tracked yet") are neutral.
- Destructive or bulky data changes: none.

## Strengths

- Empty sections are hidden rather than explained, as "UX: simple first" asks.
- Coming up and the Meetings tab now use the same wording and the same source.
- All four governing docs are updated in the same PR.

## Findings

### 🔴 Blocking (Critical) — fixed on this branch

1. `web_app/src/components/SiteHeader.tsx` / `HeaderPlaceScope.tsx`: `pagePlace` fed only the picker dialog and links;
   the visible control computed its state with `phonePlaceState(pathname, search, town)`, which had no page-town input.
   On `/jurisdiction/:id` and `/this-week/:id` the header still read "Find your town" or the saved town. Tests missed it
   because `SiteHeader.test.tsx` mocks `HeaderPlaceScope`. Fixed: `phonePlaceState` takes `pagePlace` (town half only,
   no National side on a town page), `SiteHeader` passes it to `HeaderPlaceScope`; new
   `HeaderPlaceScope.test.tsx` renders the real control and `headerPlacePhone.test.ts` covers the state.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `SiteHeader.tsx`: while the page's place loads, the header shows the saved town for a moment before switching.
- `TownFrontPage.tsx`: `upcoming` waits on its own fetch; while it is pending, the empty state can flash before Coming up
  appears.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/4576-…`, `Closes #4576`, issue has the four parts |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Scope label matches filter | Yes | after the header fix |
| Docs | Yes | `your-town-pages.md` and the other governing pages; its header claim is now true |
| Tests | Yes | every behaviour change has a test, the header control included |

## Test Coverage

Run locally on the branch: `npx tsc --noEmit` clean; full `npx vitest run` in `web_app` (471 files, 3,727 tests passed);
the header tests (5 files, 53 tests) after the fix. No Python, dbt or API change.

## Verdict

approve-with-nits. The blocking finding is fixed on the branch; merge once the required checks pass on the new head.
