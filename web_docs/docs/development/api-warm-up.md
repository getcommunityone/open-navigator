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

## Warming makes hits, and hits don't check the data (#3538)

A cached answer never asks the database whether the data changed: a worker checks the data version only on a miss, at
most once a minute ([when the version is asked](rate-limits.md#the-response-cache)). So an idle site with every answer
cached lets Lakebase sleep. The other side: after a rebuild, `warm_api` calls on a worker that already holds those
answers are hits and serve the old ones until that worker misses some other key. Restart the API after a rebuild (a
restart empties every worker's cache) and then run `warm_api`, so the warm reads are of the new tables.

