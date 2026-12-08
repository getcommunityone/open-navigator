---
title: Story snapshot hosting decision
description: The national story's first screen is served from cached API answers (in-process cache and the CDN), not from snapshot files; the page shows when its numbers were last updated.
---

# Story snapshot hosting decision

Issue [#1695](https://github.com/getcommunityone/open-navigator/issues/1695), from the outside usability reviews in #1689.
Decided 2026-12-08 on the owner's instruction to take the recommended option.

## Decision

**Option (A): HTTP caching in front of the existing API routes**, not snapshot files written by the nightly run.

- **In the API:** the response cache (#2383, `core_lib.http.response_cache`) keeps public story answers in memory for
  five minutes, with one database read per answer under a burst.
- **At the edge:** those answers carry `Cache-Control: public, max-age=60, s-maxage=300`, and the Cloudflare Cache Rule in
  [Cloudflare in front of the Space](../deployment/cloudflare.md) serves repeats without reaching the Space.

## Why

- **It's already built.** Both layers merged on 2026-12-07 for the database transfer outage (#2371). Snapshot files would
  need a writer in the nightly run, a place to host them, and a second code path in the page.
- **The data changes once a day.** The nightly publish is the only writer, so a five-minute cache is never more than
  five minutes behind what the database holds.
- **No new path to keep honest.** The page reads the same routes whether an answer is cached or not.

## Still to do on #1695

- Redeploy the Space so the cache is live (it was merged after the last deploy on 2026-11-30).
- The national story's first screen says when its numbers were last updated (AGENTS.md, "Say how current it is"). A
  cached answer is never shown as live.
