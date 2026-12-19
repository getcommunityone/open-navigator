---
pr: 4812
branch: feat/3354-place-decided-items
title: "feat(places): every decided item with vote, amount, location and businesses (#3354)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(places): every decided item with vote, amount, location and businesses (#3354)

## Summary
Adds contracted mart `gold.meeting_decision_item` → `public.meeting_decision_item` (`meeting_decision_item.sql` +290, `_schema_meeting_decision_item.yml` +115, `assert_meeting_decision_item_has_meeting_and_place.sql` +17), ODCS/ODPS contracts, serving/sync updates (`publish_public_serving.sql`, `sync_public_to_neon.py`), `GET /api/places/{jurisdiction_id}/decisions?filter=all|close&limit=50` (`api/routes/place_decisions.py`, `api/main.py`, pytest), regenerated `api.types.ts`, `PlaceDecisionsList` / `PlaceDecisionsView` mounted on `TownSections.tsx` (Vitest), and `web_docs/docs/development/place-decided-items.md`. Defers batch Census geocoding and the home numbers-card KPI row (`Refs #3354`).

## Scans
- **Secrets / Fabricated data / Destructive changes / Owner gates:** Clean. Exact-match geocoding only (`null` when unmatched); `event_decision` untouched; home numbers-card KPI deferred per `AGENTS.md` #2630/#3316.
- **Privacy and data ethics:** Clean. Verified `meeting_reading_mention.sql` on `origin/main` strips house numbers from `road_address` for non-`official`/`staff` speakers and excludes flagged/student turns upstream; `meeting_decision_item.sql` excludes `person`/`official` from `businesses[]` and excludes `int_school_board_recording`.
- **Nonprofit neutrality & UX:** Clean. Shows `NEUTRAL_LINE` verbatim with measured labels (`Passed 4–0`, `Failed 1–2`, `Close and failed`, `Organizations:`).
- **Contract & conventions:** Clean. Matches `#3354` contract and updates ODCS/ODPS/`api.types.ts` in lockstep. Branch `feat/3354-place-decided-items` (slug 19 chars), `Refs #3354`, Jira Attributes table (`MAP` / `MAP-5.1` / `SCRUM-1738`), `jcbowyer`, docs updated in same PR. Hot-file overlap noted with open PR `#4809` (`api/main.py`, `sync_public_to_neon.py`, `api.types.ts`).

## Verification
- Full diff, `meeting_reading_mention.sql` on `origin/main`, issue #3354, and open PR list inspected directly.
- Author reported: read-only `dev` dry-run (`5,241` rows, `26.59s`, `0` school boards), `models.odcs --check` (`216`), `dbt parse --no-partial-parse` exit 0, `pytest` (`5 passed`), `ruff` clean, `vitest` (`3 passed`), `tsc --noEmit` exit 0.
- Live `dev` `hosting.dbt_guard` build (`task-1104`) waits on external `pid 206017`.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- Addressed: empty-state copy in `PlaceDecisionsList.tsx` now branches on `filter === 'close'`.
- Addressed: YouTube timestamp link now uses exact hostname matching (`youtu.be`, `youtube.com`, `.youtube.com`).
- Latent follow-up: `"Pinned: A, B"` implies all locations are pinned when only one matched `event_place_geocoded` (currently `0` pins).
- Follow-up: default `limit=50` has no pagination/load-more button yet for places with >50 decided items.
