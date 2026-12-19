---
title: "DeFlock local groups"
description: "Source review, pipeline and the balance decision for the local groups listed at deflock.org/groups, shown on the license plate reader story (#2235)."
tags: [deflock, license-plate-readers, ingestion, dbt, stories]
---

# DeFlock local groups

Issue #2235. The groups' own pages are read in a follow-up, #2237. Source entry:
[DeFlock local groups in the citations](../data-sources/citations.md#deflock-local-groups).

## Source review (6 Dec 2026)

- `deflock.org` robots.txt has `Allow: /` with `Content-Signal: search=yes, ai-train=no, use=reference`. We list and
  link; nothing is trained on it.
- The list on the page comes from `cms.deflock.me/items/chapters`, whose robots.txt is `Disallow: /`. So **we never
  fetch it**, not directly and not through a headless browser. We make no request to deflock.org for this feature. The
  groups' own websites are read separately (#2237, below).
- The DeFlock code (FoggedLens/deflock) is MIT licensed.
- The page says the groups are "independently run and are not affiliated with DeFlock". We repeat that on every row's
  API response (`note`) and under the list on the story.

## How the data gets in

1. The owner saves https://deflock.org/groups from a browser (the rendered page) into `data/cache/deflock/`.
2. `python -m ingestion.deflock.groups [--html PATH] [--dry-run] [--dsn URL]` parses that file (newest `*.html` in the
   folder by default). It never fetches. It reads the page's `h2` section ("US", "Elsewhere"), `h3` state or
   "Country - Region" heading, and each list item's group name, area and link. It lands them in
   `bronze.bronze_deflock_group`; `scrape_batch_id` is the file's sha256, so loading the same file again updates the
   same rows. A file that yields no group is refused.
3. dbt `stg_deflock__group` keeps the newest batch. The mart `alpr_local_group` (PK `group_id` =
   `md5('deflock|' || lower(name) || '|' || state || '|' || coalesce(link_url, ''))`) adds `state_code` (US states only), `link_kind` by host and a
   nullable `jurisdiction_id` (a city or town of the listed area first, else a county; an area naming several places
   stays null). It is published to `public` by `publish_public_serving`. `description` is the group's own website description (#2237), null when its site was not read.
   **Group websites (#2237).** `python -m ingestion.deflock.group_sites [--limit N] [--refresh] [--dry-run] [--dsn URL]`
   visits only groups whose `link_kind = 'website'`. Instagram, Facebook, Discord, Linktree, X, Bluesky and Reddit links
   are never read (login or terms). It uses the polite reader of `ingestion.org_events` (user agent `open-navigator`,
   robots.txt and Crawl-delay honoured, at least 2 s between requests to one host, a host stops on 403/429 or a bot
   check) and keeps the page's meta description or first paragraph (at most 300 characters) and schema.org `Event`
   items with a real date (title, start date, URL) in `bronze.bronze_deflock_group_site (group_key, url, description,
   events jsonb, http_status, source_url, fetched_at)`. Emails and phone numbers are stripped; no organizer name is
   taken. `group_key` matches `bronze_deflock_group.group_key` (no database foreign key: that table's key is per
   batch); dbt `stg_deflock__group_site` tests the relationship. The story shows the description as "From the
   group's own site". A dated events list is a follow-on once real events are on record. Run it after the groups
   load, then rebuild `alpr_local_group`.
4. `GET /api/topics/license-plate-readers/local-groups?state=XX&city=...` serves it. Other topics answer
   `available: false`. `scope` says what the list is for: `city`, `state` (also when a city had no group and the
   state's groups are shown) or `national`.
5. The license plate reader story gets a **Local groups organizing against Flock cameras** screen, left out
   when the list is not published and absent from every other story.

## Balance decision (owner, 6 Dec 2026)

The screen lists groups organizing *against* Flock cameras, and it is labelled that way. We do not present it as a
neutral list. If a comparable list of groups that support the cameras is found, it will be added as its own labelled
side. Until then the story says plainly whose list this is and that the groups are independent of DeFlock.

## Served as

`alpr_local_group` builds in `gold` and is published to `public`. Its ODCS contract is
`dbt_project/contracts/alpr_local_group.odcs.yaml`.
