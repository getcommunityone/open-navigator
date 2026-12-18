---
sidebar_position: 61
title: Health wait-time sources
description: Survey of real-time and near-real-time ER and clinic wait-time data sources; what each covers, its terms, and what CommunityOne may use.
---

# Health wait-time sources

**Issue:** [#3137](https://github.com/getcommunityone/open-navigator/issues/3137)  
**Researched:** 2026-12-10 (owner prompt) and 2026-12-14 (this page)  
**Status:** decision record — no live feed cleared yet (see verdicts below)

---

## Why this page exists

The owner asked on 2026-12-10: "for health care I want to integrate with a lot of APIs so we can accurately show
real time wait times." This page records every candidate source found, with its coverage, terms and verdict, so
no session needs to repeat the research and no source is used without its terms confirmed.

Until a source is cleared, the site shows CMS's past median ER time (#3136) and links to the hospital's own
wait-time page. No figure on the site is labelled "live" or "real-time" unless a source has been cleared here.

**Safety note (from #3136):** Every health-care screen must carry "In an emergency, call 911 or go to the nearest ER
— do not rely on a wait-time estimate to decide whether to go."

---

## Candidate sources

### 1. CMS Hospital Quality Initiative — past median times

| Attribute | Value |
|---|---|
| Publisher | Centers for Medicare & Medicaid Services (CMS) |
| Coverage | ~4,500 U.S. hospitals reporting to CMS |
| Freshness | Quarterly updates (not live) |
| Data | Median ER door-to-discharge time, door-to-pain-medication time, and related quality measures |
| Terms | Public domain (federal government data) |
| Access | [data.cms.gov](https://data.cms.gov/) |
| Verdict | **Use under published terms** — CMS data is public domain. This is the basis for #3136. No live wait time, only past medians. |

**Follow-up:** [#3136](https://github.com/getcommunityone/open-navigator/issues/3136) (CMS ER visit time loader and card).

#### The loader (#3136, first slice, 2026-12-16)

`python -m ingestion.cms.timely_care` (`packages/ingestion/src/ingestion/cms/timely_care.py`) loads the OP-18b
(median time in the emergency department before going home) and OP-18c (the same for psychiatric patients) rows of the
Provider Data Catalog dataset "Timely and Effective Care - Hospital" into `bronze.bronze_cms_timely_care`: one row per
hospital (CMS certification number, `facility_id`) x `measure_id` x `end_date` (PK), with `minutes`, `sample`,
`footnote`, `start_date`, `end_date`, `dataset_id`, `release_date`, `source_url` and `fetched_at`.

- `--file <csv>` reads a downloaded copy (no network). `--download` reads the catalog entry
  (`/provider-data/api/1/metastore/schemas/dataset/items/<id>`) for the CSV link and release date, checks the title says
  "Timely", then fetches the CSV once as `open-navigator`. Refresh: quarterly, after CMS's release.
- **Dataset id:** `yv7e-xc69` is the expected id. It could not be checked from the cloud session that wrote the loader
  (data.cms.gov is outside its network), so confirm it on the catalog before the first `--download` and record the
  date here. The title check stops a wrong id.
- A hospital whose score isn't a number ("Not Available") keeps its row with `minutes` null; the mart drops it, so the
  site says nothing for that hospital, never 0.

#### The mart (#3136, second slice, 2026-12-16)

`stg_cms__timely_care` cleans the bronze rows (CCN trimmed and upper-cased), and `hospital_ed_time` (gold, published to
`public`) keeps one row per hospital x measure x period: PK (`ccn`, `measure_id`, `period_end`), with
`period_start`, `hospital_name`, `address`, `city`, `state_code`, `state` (from the jurisdictions mart), `zip_code`,
`minutes`, `sample`, `footnote`, `dataset_id`, `source_url` and `fetched_at`.

- Only reported figures: a "Not Available" row (null `minutes`) is left out, so a hospital without a figure has no row.
- `care_location_id` (FK → `care_location`) links the row to the Care Locations layer's hospital point (#3128): same
  state and 5-digit ZIP, and the same normalized street address (`normalize_address`) or name (`normalize_org_name`),
  with exactly one point matching; otherwise null. Once the `hospital` mart (#2623) exists, `ccn` becomes a foreign key
  to it. The match rate is reported after the first build.
- Contract: `dbt_project/contracts/hospital_ed_time.odcs.yaml`.

#### Loaded and matched (2026-12-18, local warehouse)

The first load is in: 9,310 bronze rows. `hospital_ed_time` holds 4,077 OP_18b rows and 3,023 OP_18c rows, one period
(2025-01-01 to 2025-12-31). 3,288 of the OP_18b rows (81%) match a `care_location` hospital point, one row per point.

#### The API (#3136, third slice)

`GET /api/health/center-clusters` (`api/routes/health_center_points.py`, see
[Care locations layer](./health-care-layer.md)) puts OP_18b on hospital points:

- Each hospital point gains `ed_median_minutes`, `ed_period_start` and `ed_period_end` (ISO dates), from its latest
  OP_18b row. A hospital with no matched row keeps nulls, never 0. Health centers and clusters never carry them.
- The response gains `ed_attribution` ("CMS Care Compare, Timely and Effective Care (OP-18b)") and `ed_source_url` (the
  file the row came from), set only when at least one point carries a figure.
- The times are a second, small query over the visible hospital points. If `hospital_ed_time` isn't published on a
  server, the hospitals still draw, without times.

The Care Locations map draws the card line (#4548): the 911 line first, then "Typical ER visit: N minutes (median,
Jan–Dec 2025)" with an ⓘ and the CMS credit. See [Care locations layer](./health-care-layer.md).

---

### 2. Health system self-published live widgets

| Attribute | Value |
|---|---|
| Examples | Northeast Georgia Health System (16 locations), Houston Methodist (MyChart widget) |
| Coverage | Individual health system; varies widely |
| Freshness | Near-real-time (minutes) |
| Access | Each system's public website; widget data served from undocumented internal endpoints |
| Terms | Each system's own terms of service; no published API |
| Verdict | **Link only.** Reading an undocumented widget endpoint without written permission violates AGENTS.md scraping rules. The wait-time number comes from internal hospital systems; no published access agreement. The safe action is to link to the hospital's own wait-time page, not to screen-scrape its widget. |

**Request text for the owner to send (do not send automatically):** "CommunityOne is a nonprofit civic data platform.
We show local health care options for residents. May we display your current ER and urgent care wait times on our
site, with attribution and a direct link to your page? We would use an API or data feed you provide, subject to
your terms. Contact: johnbowyer@communityone.com."

---

### 3. Vital (Solv Health) wait-time API

| Attribute | Value |
|---|---|
| Publisher | Vital (vitalhealthcare.com) / Solv Health |
| Coverage | Clinics and urgent care centers; U.S.-wide |
| Freshness | Near-real-time |
| Access | Requires client credentials (API key); commercial service |
| Terms | Paid tier; terms at vitalhealthcare.com |
| Verdict | **Paid — owner decides.** Needs commercial agreement and budget approval before any build. |

---

### 4. CDC National Syndromic Surveillance Program (NSSP / BioSense)

| Attribute | Value |
|---|---|
| Publisher | CDC |
| Coverage | Participating hospitals (voluntary; ~75% of U.S. ER visits) |
| Freshness | Near-real-time (daily feed) |
| Data | ER visit counts and syndrome categories; **not wait times** |
| Access | Restricted to public health agencies; requires data-use agreement |
| Terms | Not public; requires CDC data-access agreement (DUA) |
| Verdict | **Needs written permission / DUA.** Not a wait-time source. Cannot use without a data-use agreement with CDC. |

---

### 5. HHS Protect / Hospital Capacity Dashboard feeds

| Attribute | Value |
|---|---|
| Publisher | U.S. Department of Health & Human Services |
| Coverage | Hospitals reporting to HHS (COVID-era mandate; now voluntary) |
| Freshness | Weekly or less frequent |
| Data | Bed capacity, ICU occupancy; **not wait times** |
| Access | [healthdata.gov](https://healthdata.gov/) public data |
| Terms | Public domain |
| Verdict | **Not a wait-time source.** May link. No live wait figure. |

---

### 6. Google Maps / Apple Maps "busy times"

| Attribute | Value |
|---|---|
| Publisher | Google / Apple |
| Coverage | Places with enough visit data |
| Freshness | Aggregate historical patterns; not real-time |
| Data | Relative busyness, not wait times |
| Terms | Google Maps Platform Terms of Service: data may not be scraped or extracted outside the Maps JavaScript API; Apple Maps has similar restrictions |
| Verdict | **Not a wait-time source.** Must not scrape. |

---

### 7. Open-source crowdsourced feeds (e.g. HealthMap, CrowdMed)

| Attribute | Value |
|---|---|
| Publisher | Various research / community projects |
| Coverage | Sparse; U.S. plus international |
| Freshness | Variable; often stale |
| Data | Self-reported wait times; reliability is low |
| Terms | Varies by project |
| Verdict | **Low quality; defer.** Self-reported wait times are unreliable (ProPublica found even hospital-entered "seen" times are often inaccurate). Do not surface unless accuracy can be validated. |

---

## Summary verdict table

| Source | Verdict | Follow-up |
|---|---|---|
| CMS Hospital Quality (past medians) | ✅ Use under published terms | #3136 |
| Health system self-published widgets | 🔗 Link only (no permission) | Owner to send request if needed |
| Vital / Solv API | 💲 Paid — owner decides | File build issue after owner approval |
| CDC NSSP / BioSense | 🔒 Needs DUA — not wait times | — |
| HHS Hospital Capacity | 🔗 Link only — not wait times | — |
| Google / Apple Maps | ❌ Not a wait-time source; not scrapeable | — |
| Crowdsourced feeds | ⚠ Low quality; defer | — |

---

## What to show until a live source is cleared

Per #3136 and the safety rule:
- Display CMS's past **median ER visit time** for each CMS-reporting hospital.
- Link to the hospital's own wait-time page (most large systems publish one).
- Label the CMS figure clearly as "past median" or "typical wait (past data)".
- Never say "live" or "real-time" for the CMS figure.
- Always carry the 911 safety line: "In an emergency, call 911 or go to the nearest ER."

## Related issues

- [#3136](https://github.com/getcommunityone/open-navigator/issues/3136) — typical ER visit time per hospital: the CMS
  loader, the mart and the Care Locations card (#3130, listed here before 2026-12-16, is an unrelated topics issue)
- [#2623](https://github.com/getcommunityone/open-navigator/issues/2623) — hospitals and their departments
