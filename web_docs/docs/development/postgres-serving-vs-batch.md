---
title: Postgres serving vs. precomputed marts vs. batch engines
sidebar_label: Postgres serving vs. batch
---

# Postgres serving vs. precomputed marts vs. batch engines

Postgres remains the right engine for serving CommunityOne Navigator's public API (#3637): it handles many small, concurrent, indexed reads alongside user writes (auth, claims, alerts, admin actions) with a single operational surface and no cross-engine consistency lag.

When a home-page or topic endpoint takes tens of seconds, the cause is almost never Postgres itself — it is either:
1. Per-request aggregation over large marts (e.g. `topic_transcript_link`, `data_center_meeting_mention`, `meeting_bill_link`),
2. Joining a large lookup table (`meeting_body_type`, ~342k rows) before `LIMIT` or inside `SELECT COUNT(*)`, or
3. Disk contention from heavy batch `dbt build` / crawler writes sharing the same local Postgres instance.

## What goes where

| Layer | Engine | Workload |
|---|---|---|
| **Public API serving** | Postgres (`public` views over `gold`, or Neon `materialize` tables) | Indexed point lookups, small paginated lists (`LIMIT 6..50`), and reads from small precomputed serving marts (< 1 s target, typically 5–300 ms). |
| **Precomputed serving marts** | dbt in Postgres (`gold.*` -> `public.*`) | Aggregates whose inputs only change on a dbt run: `browse_directory_summary`, `recorded_meeting_year`, `topic_meeting_year`, `topic_outcome_count` (#3533), `topic_place_meeting`, `topic_place_reading`, `jurisdiction_state_aggregate` (#3404). |
| **Batch & ad-hoc analysis** | DuckDB / Delta Lake (Databricks or local Parquet) | Heavy one-off audits, full-corpus transcript scans, ML/LLM batch pipelines, and large Parquet ingests (LocalView, Open Publica bulk loads) that should never compete with live serving I/O. |

## Home page query plans (idle local Postgres, 2026-12-15)

| Endpoint | Before / cause | After | Plan summary |
|---|---|---|---|
| `GET /api/browse/summary` | 28.8 s under contention | **14.8 ms** | Reads precomputed `browse_directory_summary` (4 rows). |
| `GET /api/coverage/recorded-meetings` | 29.6 s under contention | **318 ms** | Aggregates small `recorded_meeting_year` mart (273 ms count + 45 ms top-governments). |
| `GET /api/topics/data-centers/outcomes` | 58.4 s (8.2 s idle) — 17 live queries | **719 ms** (#3533) | One indexed read on `topic_outcome_count` (2 ms) + indexed example lookups. |
| `GET /api/meetings?sort=recent&limit=6` | 20.9 s (2.0 s idle) — scanned 342k-row `meeting_body_type` twice before `LIMIT` | **199 ms** (#3637) | Deferred `meeting_body_type` join until after `LIMIT 6` (6 PK lookups) and omitted it from `COUNT(*)` when `body_type` filter is absent. |
