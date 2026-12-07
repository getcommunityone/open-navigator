---
pr: 2419
branch: fix/2416-classify-public-objects
title: "fix(hosting): classify the 38 public objects the publish tool skipped (#2416)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude (coordinator review, replaces the heuristic bot file)
head_sha: ede117d13
verdict: approve
---

# PR Review: #2419 classify the 38 public objects (#2416)

## Summary
List membership in the publish tool, plus one new Lakebase-only list. It runs no publish.

## Scans
- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** improved. The three app-written tables (`person_claim`, `person_profile_edit`, `proximity_alerts`) are now never published, and the Makefile's public backup excludes them. `student_event_video` is not served, and the API's inline filter (minors rule) is unchanged.
- **Destructive data changes:** none. The new served tables replace only their own names on Lakebase.

## Verified
- Each of the 23 `LAKEBASE_SERVING` objects is read by an API route (grep of `api/`). Each `NON_SERVING` addition has no reader, or is served through a slimmer object.
- `serving_set("prod")` equals `CIVIC_SERVING`, so the Neon dry run is unchanged at 105 objects.
- `--only` still refuses `RUNTIME_OWNED`, which now covers the new runtime tables.
- Hosting tests: 73 pass. Required CI is green.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
None.

## Verdict
**approve**
