---
title: Organizations named in meetings
description: How applicants and petitioners in Tuscaloosa meetings that are organizations are linked to mdm_organization, deterministically, with the record's own words as evidence (#1063).
---

# Organizations named in meetings

**Issue:** [#1063](https://github.com/getcommunityone/open-navigator/issues/1063) · **Story:** CIV-3.2

About 340 applicants and petitioners in Tuscaloosa meetings are businesses, churches, schools or developers. The mart
`organization_meeting_mention` links each one that names an organization to `mdm_organization`, so the organization's
page can list the meetings that name it.

## The mart

`dbt_project/models/marts/organization_meeting_mention.sql` (gold, published to `public`):

- **Grain:** one row per meeting mention (`event_person` row) that names exactly one organization.
- **Keys:** PK `organization_meeting_mention_id` = `md5('org_meeting_mention|' || event_person_id || '|' ||
  master_org_id)`. FK `master_org_id` → `mdm_organization` (a database constraint). `event_person_id` →
  `event_person` is a relationships test, because `event_person` is partitioned and its key is
  (`event_person_id`, `extracted_at`).
- **Columns:** `event_meeting_id`, `role` (`applicant` or `petitioner`), `event_date`, `jurisdiction_name`,
  `state_code`, `state`, `evidence`.

## How a mention is matched

Deterministic, never fuzzy:

1. The record's role says applicant or petitioner, in a Tuscaloosa, Alabama meeting.
2. The name as recorded (`full_name`, else `appeared_as`) reads as an organization (`classify_name_entity_type`: LLC,
   church, holdings, association and the like). An individual applicant is never matched, looked up or enriched; they
   stay as the record names them (AGENTS.md, Privacy and data ethics).
3. `normalize_org_name(name)` equals `mdm_organization.org_name_norm`, in the same state and the same city.
4. Exactly one organization matches. A name that matches two organizations ("First Baptist Church") is left out, not
   guessed.

`evidence` keeps the name and role exactly as the record gives them, for example `"Acme Holdings, LLC", Applicant`.

Decision (cloud worker 5, 2026-12-16): the city must match as well as the name and state, because common names
(churches, holdings) repeat across a state; a mention only links when the place agrees.

## Status

- Built: the mart (waits on the owner's dbt rebuild).
- Next: the organization page lists the meetings that name it (API on `api/routes/organizations.py`, then the page),
  and the match rate against the ~340 applicants and petitioners, reported after the first build.
