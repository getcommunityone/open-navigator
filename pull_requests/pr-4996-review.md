---
pr: 4996
branch: fix/4995-news-publisher-relative-date
title: "fix(news): show full outlet names and relative dates for last week (#4995)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: fix(news): show full outlet names and relative dates for last week (#4995)

## Summary

Fixes two UX defects on the town Local News tab cards:
1. `dbt_project/models/marts/place_local_news.sql` joins `{{ ref('news_outlet') }}` on bare host (matching `int_ia_local_news_site__place.sql`) and prefers `news_outlet.outlet_name` before `site.home_site_name` and `sp.site_key` (e.g. `ajc` → `Atlanta Journal-Constitution`).
2. `web_app/src/components/stance/NewsBlock.tsx` updates `newsDate()` to format timestamps within the last 7 days as relative time (`just now`, `N minutes ago`, `N hours ago`, `N days ago`), preserving the `about ` prefix for `story_at_precision = 'about'`, and keeping UTC `MMM D, YYYY` for older stories.

Author byline extraction/serving is tracked separately in #4991.

## Scope of Change

- `dbt_project/models/marts/place_local_news.sql`
- `dbt_project/models/marts/_schema_place_local_news.yml`
- `web_app/src/components/stance/NewsBlock.tsx`
- `web_app/src/components/place/PlaceNewsList.test.tsx`

## Verification

- `vitest run src/components/place/PlaceNewsList.test.tsx`: 6 passed.
- `tsc --noEmit`: passed.
- `dbt build --select place_local_news`: queued behind another agent's `hosting.dbt_guard` lock at review time; CI runs dbt/Python checks as well.

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none.
- **Destructive data changes:** none (column contract unchanged; publisher expression preference updated).
- **Nonprofit neutrality:** unaffected.

## Findings

### Blocking
- None.

### Important
- None.

### Nits
- `outlet_names` in `place_local_news.sql` computes the bare-host `regexp_replace` twice (inside and outside the subquery). It could be simplified to a single pass, though it only runs over the small `news_outlet` seed table.
- A tiny future enhancement could normalize `about 0 days ago` / `just now` edge cases or accept a `title` tooltip with the exact UTC date on hover.
