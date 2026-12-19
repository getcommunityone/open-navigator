---
pr: 4716
issue: 1181
verdict: approve-with-nits
---

# PR #4716 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/1181-search-include-county`, `Closes #1181`; the issue has all four parts. Conventional commit with co-author trailer.
- **Scans:** no secrets, no fabricated data (the county name and FIPS come from the served crosswalk lookup), no personal data, no data changes.
- **Correctness:**
  - The toggle is on only when the lookup says `one` county with a name, and the URL `county_fips` equals that county's FIPS, so a stale or hand-edited value is ignored and the scope label can always name the county.
  - `countyOn` is in both search query keys, so the results and tab counts refetch when it flips; `county_fips` is sent through `buildSearchParams`, which the API reads (it supersedes `city`).
  - The chip reads "<City> and all of <County>", matching the filter; removing it keeps the city; removing the city clears `county_fips`.
- **Verification:** vitest (24 passed across the new and the two neighbouring Search test files) and `tsc --noEmit` clean. No browser check.
- **Docs:** `search-county-broaden.md` updated in the same PR.

No blocking findings.

## Nits
- The page-level wiring (chip text, `county_fips` sent) is covered only through the component and helpers, because `renderToStaticMarkup` doesn't run queries. A browser or hook-level test would close that.
- Legislation facets and other side queries on the page still scope by city only.
