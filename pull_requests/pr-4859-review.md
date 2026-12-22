---
pr: 4859
branch: fix/4855-catalog-month-check-table
title: "fix(youtube): read gold.events_channels_search and y.state_code in catalog month check (#4855)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer
verdict: approve-with-nits
---

# PR Review: fix(youtube): read gold.events_channels_search and y.state_code in catalog month check (#4855)

## Summary

Fixes `_MONTHLY_SQL` in `packages/scrapers/src/scrapers/youtube/check_channel_catalog_months.py`
to read `gold.events_channels_search` (instead of nonexistent `public.events_channels_search`)
and `y.state_code` from `bronze.bronze_event_youtube` (since `events_channels_search` has no
`state_code` column). Adds two offline regression tests and files follow-up `#4858`.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/check_channel_catalog_months.py`
- `packages/scrapers/tests/test_check_channel_catalog_months_4332.py`

## CI Status

Pending on `0dd60ff85` (`CI - Build & Test`, `PR conventions`, `Trusted author`, `CodeQL`
queued/in progress at review time). Author verified: `5 passed` pytest, `ruff check` clean,
and live `dev` smoke runs (`--fail` writing `53,315` channel-months / `942` gov channels,
then `--dry-run --fail` exit `0`).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `_served_public_views` in `test_check_channel_catalog_months_4332.py` matches any
  single-quoted snake_case string in `publish_public_serving.sql`, not only view names.
- Unrelated `Optional`/`timezone.utc` lines were modernized by `ruff --fix` (`| None`/`UTC`).

## Verdict

**approve-with-nits**
