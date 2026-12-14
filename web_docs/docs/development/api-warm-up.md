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
