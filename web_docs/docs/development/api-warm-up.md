---
sidebar_position: 49
title: Warm the API after a rebuild
description: Why the first home page load after a dbt rebuild is slow, and how python -m hosting.warm_api fixes it (#3527).
---

# Warm the API after a rebuild

After a dbt rebuild and `publish_public_serving`, the rebuilt tables start cold. On 14 December 2026, after the
overnight read run, the first home page load waited 7 to 15 seconds on each API call (`/api/topics/data-centers/outcomes`
15.2 s, `/api/news` 12.4 s) and showed "Loading the meetings…"; the same calls took about 0.3 s once read.

`python -m hosting.warm_api` makes those first reads before anyone visits (#3527):

```bash
python -m hosting.warm_api                         # the local API, http://localhost:8001
python -m hosting.warm_api --base-url http://localhost:8001 --timeout 120
```

- **What it calls.** The paths the home page loads, taken from `logs/api.log`: the shared ones (topics, browse,
  meetings, money flow, data center sites) and each Tier 1 topic's national paths (question reads, outcomes, timeline,
  upcoming, caption facts, news, the states map). 89 paths.
- **How.** One at a time, as `open-navigator-warm-api`, with a timeout per path. It prints each path's status and
  seconds, then the total and the five slowest.
- **What it does with a problem.** A 404 or a slow path is reported, never an error, so it can't fail the step that runs
  it. It exits 1 only when the API doesn't answer at all.
- **When it runs.** At the end of the nightly crawl's Rebuild step (`.claude/commands/nightly-crawl.md`), and after any
  rebuild of served marts. The first run on 14 December took 161 s; one path (`/api/topics/access-to-health-care/outcomes`)
  is slow even when warm, tracked as its own issue.

## Every worker (#3532, #3537)

The API runs several worker processes (4 locally). With the shared second-level disk cache
(`API_RESPONSE_CACHE_SHARED_DIR`, [#3537](https://github.com/getcommunityone/open-navigator/issues/3537)), one pass of
`warm_api` (`--passes` default 1) fills the shared store so every worker serves `X-Cache: SHARED` on its first request
for a path and `X-Cache: HIT` from memory thereafter. Answers stay until the data version changes
([response cache](rate-limits.md#the-response-cache)).

## Pushing a new data version (#3551)

A cached answer never queries Postgres (`served_data_version` is no longer on the request path), so a sleeping
database (Lakebase) stays asleep on every cache hit and on boot (where the version comes from `API_DATA_VERSION` or the
local stamp file).

Instead of restarting the API after a publish, the publish step tells the API that the data changed:

```bash
curl -X POST http://localhost:8001/api/admin/cache-version \
  -H "X-Cache-Admin: $API_CACHE_ADMIN_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"version": "2026-12-15T06:00:00Z"}'
```

`POST /api/admin/cache-version` updates the response cache version, clears both the in-memory and shared on-disk
response caches (writing the stamp file so sibling workers drop their in-memory caches immediately without a DB call),
and clears all inner in-memory caches (officials index, stories, sitemap, detail meta, `_places_cache`,
`_contest_cache`, trending, ALPR, health centers, bills map, and stats).

`python -m hosting.neon.sync_public_to_neon --target lakebase` calls it when `API_BASE_URL` and
`API_CACHE_ADMIN_SECRET` are set. `python -m hosting.warm_api` moves the version before warming, so it never warms the
answers from before the rebuild (#4183):

- **`API_CACHE_ADMIN_SECRET` set:** it calls `POST /api/admin/cache-version` with a new version (`--version`, or the
  current UTC time).
- **Not set, local API** (`--base-url` on `localhost`, `127.0.0.1`, `::1` or `0.0.0.0`; the default is `http://localhost:8001`): it writes the new version to
  the stamp file the API checks on every request (`API_DATA_VERSION_FILE`, else `data_version.txt` in
  `API_RESPONSE_CACHE_SHARED_DIR`, by default `<tempdir>/open-navigator-response-cache-api`). Each worker drops its old
  answers on its next request. Run it in the same environment as the API, so both find the same file.
- **Not set, any other API:** it logs a WARNING naming `API_CACHE_ADMIN_SECRET` and warms anyway; that API keeps its old
  answers until `API_RESPONSE_CACHE_VERSIONED_TTL_S` (6 hours) runs out. Restarting it does not help.

`--skip-invalidate` skips the version move.

**After a code update.** Saved answers are also filed under the API's own code (`code_fingerprint` in `api/version.py`, a
hash of the Python files under `api/` and `packages/*/src`, read once at startup). So an API that starts with changed code
never serves an answer the old code made ([#6001](https://github.com/getcommunityone/open-navigator/issues/6001)). A
restart with the same code keeps them.

The tests that push a version (`tests/test_cache_version_admin_3551.py`) each get their own middleware registry, and a
fixture checks the real stamp file reads the same after each test (#4183): a push in a test once reached the real app's
middleware and left `v2` in it.

The `/api/search` cache is cleared at the same time; see [Search cache and query budget](./search-cache-and-query-budget.md) (#4139).
