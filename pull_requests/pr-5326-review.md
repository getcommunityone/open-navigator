---
pr: 5326
issue: 5304
branch: fix/5304-browse-causes-place-scope
title: "fix(web_app): show labelled nationwide causes when place has none"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: claude-cli (cross-model review)
verdict: approve-with-nits
---

## Summary

On the served warehouse, the state and place count marts hold no `cause` rows. A place-scoped `/browse-causes?state=AL` request therefore returned an empty list, and the page said "No causes discussed in AL yet."

The PR changes `BrowseCauses.tsx` as follows:
- When the place-scoped list is empty, it fetches the nationwide cause list through a second `useQuery` keyed `['browse-causes', null, null]`.
- It shows that list under the note "Nationwide causes — cause counts aren't available for {place} yet."
- It relabels the Filters-flyout select as "Cause (nationwide)".
- `DecisionCardList` still receives `state`, `city` and `causeId`, so the cards stay place-scoped.

It also adds:
- an API test, `tests/test_api_trending.py`, that checks the place and state queries return `[]`;
- a corrected fixture in `tests/db/test_layout_step_1_bugs_5243.py`;
- a new `BrowseCauses.test.tsx` with five cases.

Only four files changed against the merge base (`git diff origin/main...HEAD`, one commit). A plain two-dot diff against `origin/main` also shows unrelated deletions, such as `batch_jobs.py` and `pr-5318-review.md`. Those are only `main` having moved ahead of the branch, not part of this PR. Rebase or merge `main` before merge if that matters.

## Rubric

| Check | Result |
|---|---|
| Scope label matches the active filter and the numbers shown (`web_app/CLAUDE.md`) | Pass, with a nit (see Findings). The heading says `· AL`, and the pill row carries its own note saying the counts are nationwide. The pill counts and the select are labelled nationwide. The cards below are place-scoped, and the note appears directly above the pills. |
| `DecisionCardList` stays place-scoped | Pass. `state={stateCode}` and `city={scopedCity}` are untouched. The key still includes both. The new test asserts `cause=housing state=AL city=none` and `cause=all state=AL city=Tuscaloosa`. |
| No fabricated, placeholder or mocked data in a served path | Pass. All numbers come from the real API. The fixtures appear only in the test files. When both lists are empty, it shows "No causes available yet." |
| Scope in the URL, with a broaden control | Pass. The `?state=&city=` handling and the 📍 city / "All of {state}" toggle are unchanged. |
| Neutral wording (AGENTS.md) | Pass. The wording is plain and has no loaded words. |
| PII, secrets, destructive operations | None. There are no SQL or schema changes and no data deletes. |
| Tests changed with the behaviour | Pass. The old fixture inserted `cause` rows into the state and place marts, which contradicted the real warehouse. It now inserts `topic` rows and expects `[]`. |
| Issue and branch conventions | Pass. The branch is `fix/5304-…`, and the commit message follows Conventional Commits. |

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
1. **The note says the place "isn't available yet" for any empty result.**
   - `placeEmpty` is true whenever the place query returns zero causes. That also covers a place that is genuinely covered but has no cause meetings once the marts do carry cause rows.
   - In that case "cause counts aren't available for X yet" misstates the situation, and national counts appear next to a real zero.
   - Fix: reword to something true in both cases, for example "No cause data for {place}; showing nationwide causes." Or have the API say whether the marts hold cause rows for that grain.
   - Not blocking, because today's data matches the note.
2. **A selected pill's nationwide count sits next to place-scoped cards.**
   - When a nationwide pill is picked, for example "Housing 40", the cards below are filtered to AL.
   - The note above the pills covers this. Still, a reader could take "40" as the number of AL results, which breaks the intent of "our numbers always match".
   - Suggestion: hide the count badges while `usingNationwide` is true, or add "(nationwide)" to the active pill. The test suite does not cover either option.

### 🔵 Nits
- The fallback never tries state when a city comes back empty. It goes straight to nationwide. That matches today's data, where both levels are empty, but a state level would be the next step up the hierarchy.
- `placeEmpty` is derived from `data?.causes?.length` before the place query has resolved for a new scope. The `!isLoading` guard covers this. It is still worth a comment on `keepPreviousData` behaviour if that is ever turned on.
- `BrowseCauses.test.tsx` mocks `fetchTrendingCauses`, but the tests only read the pre-seeded cache through `renderToStaticMarkup`. That does not exercise the effect-driven fetch or the loading state. The "Loading causes…" branch has no test.
- In `test_api_trending.py`, the name `test_everyorg_causes_served_warehouse_shape_has_national_only` is long. The `seen_sql` assertions only check that the queries ran, not what they filtered on.
- The comment above the fallback query says the nationwide list is labelled "so the scope label matches the counts". More precisely, the note labels the counts as nationwide.

## Tests

I did not run any tests. AGENTS.md forbids whole suites here, and CI runs them on the PR.

Test files to run before merge, one at a time:
- `npx vitest run src/pages/BrowseCauses.test.tsx`
- `flock /tmp/open-navigator-tests.lock nice -n 10 pytest tests/test_api_trending.py tests/db/test_layout_step_1_bugs_5243.py`
- `npx tsc --noEmit` in `web_app`

Reading the code, the five cases are consistent with the implementation:
- React Query v5 reports `isLoading` as false for a disabled query, so `causesLoading` does not stick on the idle nationwide query.
- SSR renders from the pre-seeded cache entries, which use the same keys as the component.

## Verdict

**approve-with-nits.** The scope label, counts and `DecisionCardList` scope are consistent, there is no fabricated data, and there are no privacy, secret or destructive issues. Findings 1 and 2 are worth a quick follow-up. If you want them fixed in this PR, make that edit and re-run the three checks above. Otherwise, merge once CI is green.

## Follow-up applied
- Reworded the fallback note to "No cause data for {place}; showing nationwide causes."
- Hid nationwide count badges while `usingNationwide` is true so national counts never sit next to place-scoped cards.
