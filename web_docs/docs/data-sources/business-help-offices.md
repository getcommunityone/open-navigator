---
title: SBA business help offices
sidebar_label: Business help offices
description: The Jobs and workforce map's planned Business help layer, from the SBA's resource partners (Small Business Development Centers, SCORE chapters, Women's Business Centers), and the API that serves it.
---

# SBA business help offices

Small Business Development Centers, SCORE chapters and Women's Business Centers give free local help to people starting
or growing a business. They are the U.S. Small Business Administration's resource partners. The Jobs and workforce
story map will show them as a **Business help** layer (`?layer=business-help`), one layer at a time like the
[job centers](job-resources.md). Issue: [#2837](https://github.com/getcommunityone/open-navigator/issues/2837), part of
[#2833](https://github.com/getcommunityone/open-navigator/issues/2833).

## Status (2026-12-16)

| Piece | Status |
|---|---|
| `GET /api/business-help/points` | Built. It answers `available: false` with no points until the table below is published. |
| Source, terms and refresh | **Not confirmed yet.** The official starting point is the SBA's [local assistance](https://www.sba.gov/local-assistance) finder. Nothing is loaded until a bulk or API path and its terms are recorded on this page. |
| Loader and geocoding | Not built. Geocoding will follow the job centers (Census, then OpenStreetMap Nominatim, #2722). |
| `public.business_help_office` (dbt) | Not built. |
| Map layer | Not built. |

## Table: `public.business_help_office`

One row per office. PK `office_id`.

| Column | Type | Meaning |
|---|---|---|
| `office_id` | text | Stable id, prefixed by kind (for example `sbdc:<source id>`) |
| `kind` | text | `sbdc`, `score` or `wbc` |
| `name` | text | The office's name as the source gives it |
| `address` | text | One-line street address |
| `latitude`, `longitude` | double precision | Our geocode of the address. An office with no point is never served |
| `state_code` | text | 2-letter state code |
| `website_url` | text | The office's own page |
| `source_url` | text | The page the row came from |
| `fetched_at` | timestamptz | When the row was fetched |

Only office-level fields are stored and served. Counselor or staff names are not.

## API: `GET /api/business-help/points`

Parameters: `state` (optional 2-letter code) and `kind` (optional `sbdc`, `score` or `wbc`; any other value is a 422).

```json
{
  "state_code": "AL",
  "kind": null,
  "available": true,
  "total": 2,
  "by_kind": {"sbdc": 1, "score": 1},
  "points": [
    {"office_id": "…", "kind": "sbdc", "name": "…", "address": "…", "state_code": "AL",
     "latitude": 0.0, "longitude": 0.0, "website_url": "…", "source_url": "…"}
  ],
  "source": {"name": "U.S. Small Business Administration, resource partners",
             "url": "https://www.sba.gov/local-assistance", "fetched_at": "…"}
}
```

- **Not published yet:** `available: false`, `total: 0`, no points. The map shows an empty state and never fills in
  stand-in offices (CLAUDE.md "No Fabricated Data").
- **Database error:** 503, so a failure never looks like a place with no offices.
- An office with no name is labelled by its kind ("SCORE chapter").

Code: `api/routes/business_help.py`. Tests: `tests/test_api_business_help_points_2837.py`.
