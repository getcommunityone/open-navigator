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

Until a source is cleared, the site shows CMS's past median ER time (#3130) and links to the hospital's own
wait-time page. No figure on the site is labelled "live" or "real-time" unless a source has been cleared here.

**Safety note (from #3130):** Every health-care screen must carry "In an emergency, call 911 or go to the nearest ER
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
| Verdict | **Use under published terms** — CMS data is public domain. This is already the basis for #3130. No live wait time, only past medians. |

**Follow-up:** [#3130](https://github.com/getcommunityone/open-navigator/issues/3130) (CMS ER visit time loader).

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
| CMS Hospital Quality (past medians) | ✅ Use under published terms | #3130 |
| Health system self-published widgets | 🔗 Link only (no permission) | Owner to send request if needed |
| Vital / Solv API | 💲 Paid — owner decides | File build issue after owner approval |
| CDC NSSP / BioSense | 🔒 Needs DUA — not wait times | — |
| HHS Hospital Capacity | 🔗 Link only — not wait times | — |
| Google / Apple Maps | ❌ Not a wait-time source; not scrapeable | — |
| Crowdsourced feeds | ⚠ Low quality; defer | — |

---

## What to show until a live source is cleared

Per #3130 and the safety rule:
- Display CMS's past **median ER visit time** for each CMS-reporting hospital.
- Link to the hospital's own wait-time page (most large systems publish one).
- Label the CMS figure clearly as "past median" or "typical wait (past data)".
- Never say "live" or "real-time" for the CMS figure.
- Always carry the 911 safety line: "In an emergency, call 911 or go to the nearest ER."

## Related issues

- [#3130](https://github.com/getcommunityone/open-navigator/issues/3130) — CMS ER visit time per hospital loader
- [#3136](https://github.com/getcommunityone/open-navigator/issues/3136) — typical ER visit time feature
- [#2623](https://github.com/getcommunityone/open-navigator/issues/2623) — hospitals and their departments
