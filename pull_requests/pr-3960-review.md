---
pr: 3960
issue: 854
verdict: approve-with-nits
---

# PR #3960 review

Reviewed against `.claude/review-rubric.md`, with a read-only frontend-specialist pass whose findings were checked against the code.

- **Issue and branch:** `feat/854-decision-stance-page`, `Refs #854` (the decision page's own "No public comment recorded" remains). The issue has the four parts; the PR repeats the Attributes rows.
- **Scans:** no secrets, no fabricated data (every figure is the API's count; test rows live only in the test file), no personal data (decisions and counts only), no destructive change.
- **Rules:** the bars are inside `ChartFrame` with a takeaway title from the decisions shown and `STANCE_BAR_LEGEND` from the same palette constants the bars use. The title counts only the page's decisions and says "of these N"; the ⓘ gives the sums and "N of total shown". Plain per-decision counts, not a trend, so the shares rule doesn't apply. `?state=` drives the scope label, the query and the bars together (web_app scope rule).
- **Correctness:** query key matches the params; paging uses the API's `total`. Verified findings fixed in 66b5693:
  - a hand-edited `?page=` past the end said "No public comment recorded" and showed a broken range; it now says "No decisions on this page" with a link to the first page, and hides the pager;
  - "Most speakers" now keeps the API's order instead of re-sorting rows already ordered by net support;
  - all-tied pages no longer read "each ahead on 0 of N";
  - a dead "no comment" list (the route only returns decisions with a mart row) is removed; `keepPreviousData` stops the chart flashing on a page or sort change.
- **Verification:** `src/pages/DecisionStancePage.test.tsx` 9 passed; full `npx vitest run` 3006 passed before the fix commit; `npx tsc --noEmit` clean.
- **Docs:** `web_docs/docs/development/meeting-sentiment-design.md` (#854 section).

## Nits
- The page module exports helpers beside the component (react-refresh lint warnings), as several pages do.
- `decisionStanceBars` breaks ties with `localeCompare`, which can differ from the SQL collation within a page.

No blocking findings.
