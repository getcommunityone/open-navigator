---
pr: 5017
branch: fix/5015-local-news-jurisdiction
title: "fix(news): reassign place_local_news stories from headline place names (#5015)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: Antigravity
verdict: approve-with-nits
---

# PR Review: fix(news): reassign place_local_news stories from headline place names (#5015)

## Summary

Updates `dbt_project/models/marts/place_local_news.sql` so each Internet Archive local news story is assigned to the county, city, or town named in its headline (within the outlet's state), instead of blindly inheriting the outlet's home place (`int_ia_local_news_site__place.jurisdiction_id`). Counties rank before cities/towns, exact jurisdiction names are matched (no suffix stripping), city names followed by `County`/`Parish`/`Borough` are skipped, state names and names shorter than 4 characters are excluded, and ties prefer the outlet's `home_jurisdiction_id`. Stories with no matching place in the headline fall back to the outlet's home place.

## Scope of Change

- `dbt_project/models/marts/place_local_news.sql`
- `dbt_project/models/marts/_schema_place_local_news.yml`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## Verification

- `python -m hosting.dbt_guard -- build --project-dir dbt_project --select place_local_news`: `PASS=24 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=24` (both unit tests, table build, 4 schema tests, and hooks).
- Verified `public.place_local_news` across all 34 rows (AL, GA, MD, MN, WA):
  - Tuscaloosa Thread & WVUA 23 stories for Greensboro (`greensboro_0131720`), Walker County (`walker_01127`), and Tuscaloosa County (`tuscaloosa_01125`) are reassigned out of City of Tuscaloosa (`tuscaloosa_0177256`).
  - Atlanta Journal-Constitution & Rough Draft Atlanta stories for Fulton County, DeKalb County, Brookhaven, Dunwoody, Norcross, Stone Mountain, and Tucker are reassigned out of Atlanta.
  - Bemidji Pioneer stories for Beltrami County, Monticello, Nisswa, and St. Cloud are reassigned out of Bemidji, and all 4 Bemidji stories stay on `bemidji_2705068`.

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none.
- **Destructive data changes:** none.
- **Neutrality / nonprofit rules:** unaffected (information and research only).
- **Docs with the change:** `web_docs/docs/data-sources/internet-archive-local-news.md` updated.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

- `"Alabama Offensive Coordinator Hot Board"` (`tuscaloosathread.com`) remains in `place_local_news` because it matched the generic keyword `board` — separate keyword false-positive issue, out of scope for jurisdiction reassignment.
- `"Audi plant approval is an ‘early Christmas present,’ Macon mayor says"` (`ajc.com`) stays on Atlanta because Macon is a consolidated city-county (`Macon-Bibb County`) in `jurisdictions` rather than bare `Macon`.
