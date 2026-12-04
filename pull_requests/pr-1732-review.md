---
pr: 1732
branch: docs/1730-usability-design-phone-work
title: "docs(web_docs): the usability design page records what the phone work built and found"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: docs(web_docs): the usability design page records what the phone work built and found

## Summary

The PR brings the usability design page up to date with the phone work of December 4, 2026: four findings built, four
found along the way, the order of what is left, and a new section on checking in three browser engines. The reviewer
checked every issue and pull request number against GitHub and found the page's facts right. One sentence on the page
disagreed with comments in a check script; the page was the one that matched what was measured, so the comments were
corrected.

## Scope of Change

- Files changed: 1 (+50 / -17) in the first commit; 2 with the review fix (comments in one e2e script), plus this
  review file
- Areas touched: web_docs; comments in `web_app/e2e/site-squares.check.mjs`
- Commits:
  - c7de1225 docs(web_docs): the usability design page records what the phone work built and found
  - ef78fea3 docs(web_docs): the site-square check's comments say which engines move a tap
- Range reviewed by the subagent: `origin/main`..c7de1225. The second commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

The docs build was not run locally; the CI check covers it. `node --check` passes on the script whose comments
changed.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Documentation, and two comments.
- Personal data, privacy and data ethics: clean. No person is named.
- Destructive or bulky data changes: clean.

## Strengths

- Checked with `gh`: #1699, #1702 and #1727 are closed; #1700, #1722, #1724, #1726 and #1731 are open; #1723, #1725,
  #1728 and #1729 are merged; #1723, #1725 and #1728 close #1702, #1699 and #1727; #1729 says `Refs #1700`. Every
  "Built" row pairs the right issue with the right pull request, and titles match the page's descriptions.
- Checked by reading: `pointerInViewBox` and its comment, the square's percentage transform and the `downType` ref in
  `UnitMatrixChart.tsx`, `NO_LINK_HOSTS`, and the three check scripts with their `--browser` option all exist and say
  what the page says.
- Form: frontmatter intact, the in-page anchor and the relative link resolve, "Left, in order" runs 1 to 8, no issue
  is in both "Built" and "Left", the new table rows have the right number of cells, no bare `<` or `{` in the added
  lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The page and a check script disagreed about which engines move a tap. Fixed on the branch, in the script.** The
   page says mobile Chromium and WebKit move a tap that lands between two targets onto the nearer one, and Firefox
   doesn't. The comments in `web_app/e2e/site-squares.check.mjs` said WebKit left the tap alone. The measurement of
   December 4 settles it: in WebKit a tap at (96.7, 419.3) arrived as a click at (92, 415) on the square to its left,
   and the final runs printed "the browser moved the tap" on both phone profiles in Chromium and in WebKit, and "the
   tap asked which of 2" in Firefox. The page stands; the two comments now say the same.

### 🔵 Nits / suggestions (Minor)

1. **The link to #1722** read as if that issue were about running the checks in CI. It is about two checks that fail
   on main, and it asks whether the checks should run in CI. The sentence now says so. Fixed.
2. **#1700 reads "Built" in the findings table while the issue is open.** The cell says why ("the link policy is the
   owner's call, so the issue stays open"). No change.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `docs/1730-usability-design-phone-work`; `Closes #1730`; the issue has the four parts |
| Conventional Commits | Yes | `docs(web_docs): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | Under `web_docs/docs/development/`, kebab-case, frontmatter; the rule the work produced is written down with its reasons |
| Tests | n/a | No behaviour change; two comments in a script |
| Other rules | n/a | No code |

**Issue #1730 "Done when":** the findings table marks #1699, #1700 and #1702 built and has rows for #1724, #1726 and
#1727 (met, and #1731 as well); "Built" lists the four pull requests and "Left, in order" starts with what is next
(met); "Waiting on the owner" carries the link policy and names `NO_LINK_HOSTS` (met); a section records the
three-engine rule with the checks that do it (met); the docs build (CI).

## Test Coverage

No behaviour changes, so no tests. The page's numbers were checked against GitHub, and its engine claims against the
code and the day's measurements. Not checked: the docs build locally; the claims about engines were not re-measured
for this review.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit.
