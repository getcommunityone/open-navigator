---
pr: 4106
branch: fix/4085-resident-gave-address
title: "fix(dbt): count speakers who give a home address as residents"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: claude-code (author's agent)
head_sha: 4b026fe387378f1f18c878482780f06a0ff25954
verdict: approve
---

# PR Review: a speaker who gives a home address is a resident (#4085)

## Summary

A speaker the transcript reader called an official, staff or unknown, who gives their own address at the microphone, is
now counted as a resident. "I live in the district" alone does not count. The flag stays in gold; no address is served.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none. Test rows use made-up names and addresses.
- Personal data: no address is stored in the new tables, only that one was given and its kind (home or stated).
  `speaker_gave_address` is in gold only, not in a served view. Turns of people now read as residents get the resident
  redaction, so this change serves less private data, not more.
- Destructive changes: none.

## Checked on the local warehouse, 2026-12-16

| Check | Result |
|---|---|
| `meeting_reading_turn` rows | 369,884 before and after |
| Speakers moved to resident | 37 (28 official, 3 staff, 6 unknown), each read by hand |
| Public sides | for 282 to 284, against 469 to 470 |
| Official sides, for | 324 to 322 |
| Chair turns sharing a label with a flagged resident | still served (an earlier build dropped 143; fixed) |
| Build and tests | 44 of 44 pass |

`topic_place_reason` and `topic_place_reason_person` were rebuilt because they read the sides. Both hold 0 rows, as
before: nothing has been loaded into `bronze_meeting_side_reason` yet.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `meeting_reading_turn` took 21 minutes to rebuild.

## Verdict

**approve**
