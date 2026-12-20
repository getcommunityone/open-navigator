---
pr: 4957
branch: fix/4927-school-district-channel-gate
title: "fix(discover): accept school-district channels titled \"<place> Schools\" or \"Board of Education\""
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (read-only review of the range; no specialist subagent)
verdict: approve
---

# PR Review: fix(discover): accept school-district channels titled "<place> Schools" or "Board of Education"

## Summary
The Discover channel gate required a searched school-district title to hold the district's whole legal name, so "Winston County Schools", "Valdez City Schools" and "Winston County Board of Education" failed with `title_does_not_name_this_government` even when the description named the state. This PR treats a school-district title that names the district's place with Schools, Public Schools, City Schools, County Schools or Board of Education as naming the district, and keeps the existing state-or-website evidence rule. Live calls of `_searched_channel_rejection` after the change keep those three titles when the state is present, still refuse them with no tie, and still refuse a single school, another district, a sheriff, a newsroom, and "City of Valdez, Alaska". Verdict: approve. This file replaces the CI bot auto-review.

## Scope of Change
- Files changed: 3 (+114 / -2), plus this review file
- Areas touched: packages/scrapers, web_docs
- Commits:
  - d43690233 fix(discover): accept school-district channels titled "<place> Schools" or "Board of Education"
  - 5675616b0 docs(pr-4957): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `662bd9a9c..d43690233`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | skipped (no frontend change) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pass |
| Trusted author | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Tests use labelled channel titles; no served figures.
- Personal data: clean. No student is named or tagged.
- Destructive data changes: clean.

## Strengths
- The name check is limited to `school_district` and still requires the state or the district website.
- Place extraction strips the legal tail (`School District`, `Unified School District`) and keeps the place (`Winston County`, `Valdez City`).
- Single-school titles that contain "High School" or "Football" are refused unless the district's own name holds those words.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- The form `"schools"` is broad: a title such as "Winston County Schools Foundation" would also match if it named the place. Acceptable for this gate, which still needs a state or website tie.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/4927-school-district-channel-gate`; PR closes #4927 |
| Conventional Commits | yes | `fix(discover): ...` |
| No fabricated data | yes | |
| New Python in packages/ | yes | Change is in `packages/scrapers` |
| Scope label matches filter | n/a | No filter change |
| Match evidence on filtered tiles | n/a | |
| Docs | yes | Gate note on `vidnavigator-youtube-search.md` |
| Tests | yes | Regression cases for each Done-when title |
| Shared libraries | yes | Full scrapers suite: 1671 passed, 2 skipped |

## Test Coverage
- Reproduced the three failing titles on `origin/main` before the change.
- After the change: those titles kept with state; refused with no tie; football, other district, sheriff, newsroom, and city channel still refused.
- `pytest packages/scrapers/tests`: 1671 passed, 2 skipped.
- After merging current `origin/main`: 82 passed on the gate, VidNavigator, and participation tests.
- `ruff check` on changed Python: clean.
- `npm run build` in `web_docs`: succeeded.

## Verdict
approve. Merge once required CI is green on the latest commit and there is no conflict with `main`.
