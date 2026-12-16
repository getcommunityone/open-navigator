---
pr: 3996
branch: feat/3390-speaker-capacity-mart
title: "feat(dbt): meeting_speaker_capacity mart with the nonprofit match"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: cloud worker 3 (coordinator)
verdict: approve-with-nits
---

# PR Review: feat(dbt): meeting_speaker_capacity mart with the nonprofit match

## Summary
Adds the `bronze_meeting_speaker_capacity` source, its staging view and the mart `meeting_speaker_capacity` (one row
per speaker per capacity), with the nonprofit match on `mdm_organization`. Rows exist only for evidence turns
`meeting_reading_turn` serves, so flagged, private-flagged and student turns give no row. `accepted_values` limits
capacities to the allowed ten. `dbt parse` and `dbt compile` pass; the compiled SQL parses in Postgres. Not
published to `public`. Held for the owner's dbt rebuild.

## Scope of Change
- Files changed: 7 (staging source, staging model and schema, mart and schema, meeting-mentions.md, this review)
- Areas touched: dbt_project, web_docs
- Range reviewed: `origin/main..feat/3390-speaker-capacity-mart`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit; merge held (`hold: dbt rebuild`) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. No text column; a capacity is a label; no sensitive value can pass the accepted_values test; an org name is kept
only for business, nonprofit or advocacy group. No deletes.

## Strengths
- The FK `(video_id, evidence_turn_id)` matches `meeting_reading_turn`'s primary key `(video_id, turn_id)`.
- The nonprofit match needs a unique normalized name among nonprofits with an EIN.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The nonprofit match is counted across all states; a common name shared by two nonprofits gives no match, by design.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| dbt for transforms, no dim_/fact_ | ✅ |
| PK and FK constraints | ✅ |
| Privacy (no sensitive traits, First L.) | ✅ |
| Docs with the change | ✅ meeting-mentions.md |

## Test Coverage
Schema tests: PK, unique grain, relationships to `mdm_organization`, accepted_values on capacity (staging and mart).

## Verdict
approve-with-nits (held: `hold: dbt rebuild`)
