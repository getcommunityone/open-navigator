---
pr: 5119
branch: fix/4841-rekey-stale-topics
title: "fix(dbt): give the older of two topic rows that share an id its own"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 60e6d061c
verdict: approve-with-nits
---

# PR Review: fix(dbt): give the older of two topic rows that share an id its own

Reviewed by the session that wrote it.

## Scans

Secrets, fabricated data, personal data, privacy, neutrality: nothing found. Data change: 9 `event_topic` rows get a new key and id; no row is deleted.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. Checked against the local warehouse on 2026-12-23:

- A dry run of the macro finds 9 pairs and 9 rows to change, then rolls back.
- No other table or foreign key holds `event_topic_id`.
- The issue's other checks hold: 0 duplicate `extraction_key`s in `event_decision`, and 0 videos with two models' decisions.

### 🔵 Nit (Minor)

- The repair has not run yet: the topic job holds the dbt lock. #4841 stays open until it has.
- A saved link to one of the 9 shared ids will open the newer topic row.

## Verdict

Approve with nits.
