---
title: Town website coverage
sidebar_label: Town website coverage
description: How active New England towns get websites, consolidated city-town inheritance, and why statistical places are not served a URL (#2577).
---

# Town website coverage

Issue: [#2577](https://github.com/getcommunityone/open-navigator/issues/2577).

## Serving rules (2026-12-21)

- **Coverage** counts only `is_government` rows (`funcstat` A/B/C, plus reviewed overrides). Census-designated places
  and other statistical subdivisions (`funcstat` S) never count as missing a government website.
- **`website_url` on `public.jurisdictions`:** a `funcstat` S place is always served `NULL`, even when a source still
  attaches a URL in `int_jurisdiction_websites`. Own-site checks for CDPs can land later as an explicit allow; until
  then nothing statistical is shown as a government site.
- **Consolidated city-towns (Census FUNCSTAT C townships):** when the town row has no website of its own, it inherits
  the same-named municipality's site in the same state. That closes Connecticut's gap (Bridgeport, Hartford, New Haven,
  and the other city-town rows that sat beside a city that already had a `.gov`).

## New England town coverage (local warehouse)

Measured on `public.jurisdictions` before the consolidated inherit (2026-12-21):

| State | Active towns | With URL | Share |
|---|---:|---:|---:|
| CT | 169 | 150 | 88.8% |
| ME | 459 | 388 | 84.5% |
| MA | 293 | 293 | 100% |
| NH | 221 | 218 | 98.6% |
| RI | 31 | 31 | 100% |
| VT | 237 | 226 | 95.4% |

After inherit, CT's 19 FUNCSTAT C town rows that matched a city site should reach **169/169**. Maine stays below 90%:
71 active towns (including 18 plantations) have no URL in league, state directory, Wikipedia, or Wikidata matches in
the warehouse. Filling Maine needs a Maine municipal directory source, not a guess.

## Tests

- `assert_town_websites_attach_to_town` — Lexington, MA town holds `lexingtonma.gov`
- `assert_ct_consolidated_town_inherits_city_website_2577` — Bridgeport, CT town inherits the city site
- `assert_cdp_not_served_website_2577` — no `funcstat` S row is served a `website_url`
