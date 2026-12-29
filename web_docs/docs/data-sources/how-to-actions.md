---
title: How Do I actions by jurisdiction and body
sidebar_label: How Do I actions
description: Standard table for resident "How Do I" actions, directions, and electronic submissions across every governing body in a jurisdiction.
---

# How Do I actions by jurisdiction and body

The warehouse table `public.how_to_action` records resident "How Do I" actions, directions, and electronic submissions for each jurisdiction and governing body — separately from `public_service_link` (one official page per place and service, [Public service links](./public-services.md)). Issue: [#4989](https://github.com/getcommunityone/open-navigator/issues/4989).

## Grain and keys

- **Grain:** one row per (`jurisdiction_id`, `body_key`, `action_key`).
- **Primary key:** `how_to_action_id` = `md5(jurisdiction_id || '|' || body_key || '|' || action_key)`.
- **Foreign keys:**
  - `jurisdiction_id` → `jurisdictions.jurisdiction_id`
  - `governing_body_id` → `governing_body.governing_body_id` (nullable for jurisdiction-wide actions or bodies not yet in `governing_body`).
- **Scope:** Leave `body_key` empty in the seed for jurisdiction-wide actions (normalized to `'__jurisdiction__'`, `scope = 'jurisdiction'`). Otherwise use the matching `governing_body.body_key` (`scope = 'body'`, for example `governing_body` for a city council, `planning_zoning`, `board_of_adjustment`, or `committee:finance_committee`).

## Standardized fields

- **`action_key`:** `contact_office`, `find_representative`, `find_police_zone`, `open_records`, `electronic_submission`, `public_comment`, `meeting_directions`, `proclamation`, `city_hall_tour`, `claim_for_damages`, `enotification`.
- **`channel`:** `portal`, `web_form`, `email`, `phone`, `in_person`, `mail`, `page`.
- **`label`:** The action's own wording on the official site.
- **`steps`:** `" | "`-separated steps in the official page's own wording (matching `public_service_link_curated`).
- **`source_url` & `checked_date`:** Official source URL and date read. Re-check rows within 365 days.

## Neutrality

Contact, comment, and submission rows use neutral words for every body and jurisdiction and never pre-fill a position (`AGENTS.md`, "Nonprofit and neutral").

## Source seed

Edit `dbt_project/seeds/how_to_action_curated.csv`, then:

```bash
cd dbt_project
dbt build --select how_to_action_curated how_to_action
```

## Pilot coverage (2026-12-20)

- **Atlanta, GA (`atlanta_1304000`, `body_key = 'governing_body'`):** 8 "How Do I..." links from `https://citycouncil.atlantaga.gov/how-do-i`.
