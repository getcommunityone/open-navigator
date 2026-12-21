---
sidebar_position: 48
title: Offloading Discover website reads to Azure (design)
description: Design for reading government websites in Azure Blob batches with local fallback, no database in Azure, deterministic host splitting, and owner approval before any cloud run (#4687).
---

# Offloading Discover website reads to Azure

Issue: [#4687](https://github.com/getcommunityone/open-navigator/issues/4687).

## Goal

Reading governments' websites is Discover's slowest step (~84,000 places remaining as of 2026-12-18) and uses no
YouTube API quota. This design lets an Azure worker read websites **without running a database in Azure**, using
plain JSONL files in Blob Storage, while this machine stays the fallback and keeps all YouTube traffic.

With Azure turned off, Discover runs identically to today.

## Blob layout (`discover-sites`)

| Prefix | One JSON line per place | Fields |
|---|---|---|
| `todo/<batch>.jsonl` | Candidate website assigned to Azure | `jurisdiction_id`, `entity`, `state_code`, `geoid`, `website_url`, `host`, `lease_until` (UTC ISO-8601) |
| `done/<batch>.jsonl` | Result written back by the worker | `jurisdiction_id`, `entity`, `state_code`, `geoid`, `youtube_links` (`https://` YouTube URLs only), `outcome`, `read_at` (UTC ISO-8601) |

Allowed `outcome` values: `ok`, `no_links`, `blocked_403`, `rate_limited_429`, `bot_check`, `timeout`, `error`.
Only `ok` and `no_links` stamp `site_checked_at` on import; `blocked_403`, `rate_limited_429`, `bot_check`, `timeout`,
and `error` stay unchecked so the place is never silently marked done.

## Host splitting and YouTube boundary

- **One host, one machine.** `scrapers.youtube.discover_offload.assign_worker()` hashes the normalized host
  (`discover_speed.site_host`, BLAKE2b 8-byte bucket in `[0, 1)`). A host assigned to Azure (`bucket < azure_share`,
  default `0.5`) is never read locally during that lease, and vice versa.
- **No YouTube in Azure.** Empty URLs, malformed URLs (`is_malformed_website_url`), and `youtube.com` / `youtu.be`
  URLs (`is_youtube_url`) always stay local (`"local"`). Guessed handles and YouTube API searches stay on this
  machine because cloud IPs trigger more bot checks on `youtube.com`.
- **Same scraping rules everywhere.** `open-navigator` user agent, one request at a time per host, and stop
  immediately on `403`, `429`, or a bot check.

## Lease expiry and fallback

- Every exported `todo` row carries a UTC `lease_until` (default: 2 hours from export).
- `expired_leases(todo_rows, done_rows)` returns any `todo` row without a matching `done` result whose
  `lease_until <= now`, so this machine picks it back up cleanly.
- Importing `done/<batch>.jsonl` defaults to dry-run; `--apply` calls the existing `stamp_site_checked()` helper
  on the local warehouse (`OPEN_NAVIGATOR_DATABASE_URL`).

## Skipping leased hosts here

`load_missing_county_channels.py --offload-todo <todo.jsonl>` (repeatable) makes local Discover skip every place whose
website host has a lease that hasn't run out, so the two machines never read one host at the same time. The files are
read once, when the run starts. Expired leases, places with no website and YouTube URLs stay local. Without the flag,
Discover runs as before.

A site search that times out or can't connect now ends the site search on that host, instead of trying the other
guessed search addresses.

## Local CLI

```bash
python -m scrapers.youtube.discover_offload export --input places.json --out todo/batch-001.jsonl
python -m scrapers.youtube.discover_offload import --input done/batch-001.jsonl
python -m scrapers.youtube.discover_offload import --input done/batch-001.jsonl --apply
python -m scrapers.youtube.discover_offload run --input places.json --workdir /tmp/offload
```

`run` exports a todo batch on this machine. `--upload` and `--start-job` call `az` only when the owner has already
applied the Discover resources. `--run-local` starts local Discover and skips hosts leased in that todo file.
The old `scripts/run_discover_offload_azure.sh` is gone (#5062).

## Worker

`python -m scrapers.youtube.discover_offload_worker` reads one `todo` batch and writes its `done` file. It needs no
database, so it runs the same way in Azure and on this machine:

```bash
python -m scrapers.youtube.discover_offload_worker --todo todo/batch-001.jsonl --done done/batch-001.jsonl --pool 8
```

- It reads each site with the reader Discover uses (`YouTubeChannelDiscovery.read_site`), so the scraping rules are
  the same: the `open-navigator` user agent, one read at a time per host, and a `403`, `429` or bot check ends that
  site's read.
- A row whose `lease_until` has passed when its read would start is skipped (checked at the start of the batch and
  again before each read), because this machine may be reading that host again.
- The site timeout (`--site-timeout`, default 300 s) starts when the read starts, not while the place waits for a
  slot.
- `done` rows also carry `embedded_video_ids` and `seconds`; `import` ignores fields it doesn't use.
- In Azure, set `SCRAPE_VPN_BYPASS_RETRY=false` and `OPEN_NAVIGATOR_DIRECT_FALLBACK=0`: there is no VPN or home line
  there. Leave `YOUTUBE_REQUIRE_VPN` at its default, so any YouTube fetch is refused in Azure. Playwright is optional:
  without it the browser fallback is skipped.

**Measured on this machine (2026-12-19, 30 New York special districts and townships, pool 8):** median 117 s a site,
mean 114 s; 17 no links, 5 found links, 3 `403`, 3 errors, 2 timeouts; 130 MB of memory. One worker at pool 8 reads
about 250 places an hour.

## Compute choice, cost estimate, and owner gate

**State on 2026-12-21 (#5062):** the Terraform in `infra/azure/services/discover_offload.tf` creates nothing while
`discover_offload_image` is empty, which is the default. `Dockerfile.discover-worker` is gone until the worker can
read `todo` and write `done` in Blob storage (#4687). Export, upload and import live in
`python -m scrapers.youtube.discover_offload`. No script applies Terraform; only the owner does, after reading the plan.

Clearing `discover_offload_image` after the resources exist would remove them. The container has `prevent_destroy`, so
Terraform stops with an error instead: that is on purpose, because the container holds batch files.

No Azure resource, Databricks job, or Terraform change is deployed by this PR. Before any cloud run:

1. Measure wall time and cost per 10,000 places on a small sample (compare a Databricks job on existing credits vs.
   an Azure Container Apps Job).
2. Present the measured cost per 10,000 places and the month's budget to the owner for written approval.
3. The owner deploys any Terraform or bundle changes.
