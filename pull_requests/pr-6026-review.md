---
pr: 6026
issue: 6021
branch: perf/6021-my-block-speed
title: "perf(web_app,api): speed up My block loading, bundle chunking, money-flow, and cold startup (#6021)"
author: getcommunityone
reviewed_at: 2027-01-01
reviewer: antigravity (self-review; requires independent second-model or owner review before merge)
head_sha: 415e57ae6
verdict: approve-with-nits
---

# PR Review: perf(web_app,api): speed up My block loading, bundle chunking, money-flow, and cold startup (#6021)

> **Self-review note:** Written by the implementing agent. Do **not** self-merge — leave open for independent second-model or owner review and merge.

## Summary
Targets the concrete slowdowns observed on `/?scope=block` locally across frontend waterfalls, wasted queries, JS chunk fragmentation, an unindexed `money-flow` join, and cold-worker startup stalls.

## Scope of Change
- 6 files changed (+126 / -32):
  - `api/main.py` — background `asyncio.create_task(_warm_officials())` in `startup_event()` to pre-warm `privacy_redaction.ensure_officials()`, skipped under pytest or when `API_WARM_OFFICIALS_ON_STARTUP` is `0`/`false`/`no`.
  - `api/routes/money_flow.py` — added `AND f.c1_event_id = d.c1_event_id` to `_SPENDING_SQL`'s `JOIN event_financial_item f` (0 mismatches across 7,601 rows) and released the initial `place_id` lookup connection before running `_spending`, `_grants`, `_economy`, and `_government` concurrently via `asyncio.gather`.
  - `web_app/src/components/feed/Feed.tsx` — added `enabled = true` to `useTopics(scope, enabled)` and disabled it while `block` (`Boolean(own.town) && isBlock(params)`) is active.
  - `web_app/src/components/feed/Feed.test.tsx` — added regression test `"does not fetch decision topics when scope=block is active"`.
  - `web_app/src/pages/HomeV9.tsx` — pre-fires `useMyNeighborhood(isBlock(urlParams) ? user?.id : null, 'decision')` near the top of `HomeV9` sharing `BlockFeed`'s cache key.
  - `web_app/vite.config.ts` — relaxed WSL2 dev watcher polling (`interval: 1000` + ignored `node_modules`, `.git`, `dist`, `../api/static`), and configured Rolldown `codeSplitting` (`minSize: 20_000`, `vendor-react`, `vendor-query`, `vendor-maps`, `vendor-charts`, `vendor-icons`, and scoped `app-shared`).

## Verification
- `npx tsc --noEmit`: 0 errors.
- `npx vitest run src/components/feed/Feed.test.tsx`: `37 passed (37)` (earlier `BlockFeed.test.tsx` + `HomeV9.sectionOrder.test.ts`: `28 passed`).
- `pytest tests/test_api_money_flow_spending_4217.py tests/test_money_flow_not_served.py tests/test_privacy_redaction_event_loop_3479.py`: `30 passed in 8.71s`.
- `vite build`: succeeded in `34.82s` (`app-shared-Bu3B65oz.js`: `935.63 kB` raw / `309.69 kB` gzip; `index-BqQ2EsNS.js`: `356.26 kB` raw / `110.75 kB` gzip; total JS assets `317+` → `157`; PWA precache `417` → `186`).
- Playwright verification on temporary `:8099` built bundle (stopped after verification):
  - Signed-out `/?scope=block`: `load_ms=2194`, `js_count=9` (down from `141` / `4256ms`), `meetings_topics=0`, `pageerrors=0`.
  - Signed-in `/?scope=block` (mocked `/api/auth/me`, `/api/follows`, `/api/me/locations`, `/api/me/neighborhood`): `js_count=9`, `meetings_topics=0`, `GET /api/me/neighborhood?kinds=decision` fired at `t+4258ms` right alongside `GET /api/follows` at `t+4233ms`, `pageerrors=0`.
  - Desktop (`1280x800`) and phone (`390x844`) smoke checks on `/`, `/?scope=block`, `/reels`, `/meetings`: all 8 HTTP `200`, `overflow=False`, `pageerrors=0`.
    - Desktop `/?scope=block`: `1554 ms`; Phone `/?scope=block`: `1515 ms`; Phone `/meetings`: `1999 ms`.
- Local `money-flow` benchmark (cold Stockbridge MISS): `716.5 ms` → `98.3 ms` (7.3× faster); Tuscaloosa HIT: `7.8 ms`.
- Startup log check: `privacy_redaction` pre-warmed 4,186 governments and 52 states of officials ~3s after `API READY`.

## Findings
- **Blocking:** None.
- **Neutrality & content safety:** No copy, prompt, ranking, or data-filtering logic changed.
- **Nits:**
  - `index.html` still modulepreloads `vendor-maps` (`323.34 kB` raw / `99.83 kB` gzip) and `vendor-charts` (`364.45 kB` raw / `95.54 kB` gzip) because a static import path from `index` / `app-shared` still references them; splitting those out cleanly (e.g., lazy-loading map/chart consumers reachable from the root shell) is a good follow-up if initial gzip weight matters further.
  - `vite.config.ts` emits Rolldown's standard warning for chunks > 500 kB (`app-shared-Bu3B65oz.js` is `935.63 kB` raw / `309.69 kB` gzip).
  - The temporary local `:8099` daemon was stopped; `:5173` (Vite dev server) and `:8001` were left untouched.
