---
pr: 4999
issue: 4989
verdict: approve
---

# PR #4999 Review — `feat(civic): add how_to_action seed/mart and Atlanta council roster (#4989)`

## Summary
Clean, minimal implementation adding `how_to_action_curated` seed and `public.how_to_action` mart for jurisdiction- and body-scoped "How Do I" actions, seeding Atlanta City Council's 8 links, adding `CURATED_ROSTERS["atlanta"]` (16 council members), updating Atlanta's crawl URL to `https://citycouncil.atlantaga.gov/home`, and documenting the table in `web_docs/docs/data-sources/how-to-actions.md`.

## Checks
- **Neutrality & privacy:** Neutral labels matching the official site's own wording; public officials and official city contact info only; no positions pre-filled.
- **Data contract & grain:** `how_to_action` has explicit grain `(jurisdiction_id, body_key, action_key)`, PK `md5(jurisdiction_id|body_key|action_key)`, enforced contract, `not_null`, `unique`, `accepted_values`, and FK to `jurisdictions`.
- **Scraping policy:** Stopped immediately on Akamai `Challenge Validation` page; no bypass or spoofing.
- **Verification:**
  - `pytest packages/scrapers/tests/test_municipal_council_roster.py -q` → 14 passed.
  - `load_council_officials --city atlanta` → 16 rows upserted into `bronze.bronze_officials_scraped`.
  - `hosting.dbt_guard -- build --select how_to_action_curated how_to_action stg_scraped__official contact_official` → `PASS=38 WARN=0 ERROR=0 SKIP=0`.
  - Verified in warehouse: `gold.how_to_action` (`atlanta_1304000`) has 8 rows; `gold.contact_official` (`Atlanta Government`, `GA`) has 17 rows.

## Blocking findings
None.

## Nits
None.
