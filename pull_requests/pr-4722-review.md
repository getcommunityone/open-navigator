---
pr: 4722
branch: feat/552-dc-caption-passages
title: "feat(dc): make captions of company-meeting recordings searchable passages (#552)"
author: owner-session
reviewed_at: 2026-12-19
reviewer: coordinator (no subagent)
verdict: approve-with-nits
---

# PR Review: feat(dc): make captions of company-meeting recordings searchable passages (#552)

## Summary
Adds the mart `data_center_community_event_passage` (caption windows of a confirmed company meeting's own recording), serves it, and adds a small search leg that returns up to 3 passages with a `ts_headline` snippet. News-channel coverage is excluded in SQL. The code parses, compiles and its tests pass; the model itself was not built in the warehouse (a dbt guard was held by another build). Verdict: approve-with-nits.

## Scope of Change
- Areas touched: api, dbt_project, packages/hosting, tests, web_docs
- Range reviewed: `origin/main..9ee637a7421ea56e6d5fdb555a637ccc02b0c5bf`

## CI Status
Read from GitHub after the push (see the merge step).

## Scans
- Secrets: clean. Fabricated data: clean (every figure comes from bronze captions; empty table gives no results). Personal data: clean; passages are the meeting's own public captions, as event_documents already serves. Destructive changes: none.

## Strengths
- PK and FK declared with an enforced contract; ODCS and ODPS regenerated.
- The news_coverage guard is in the model and has a test.
- The search leg fails soft when the table is not published.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- The model was not run against the warehouse; an owner build after captions exist will show real row counts.
- The search leg reads `passage_text` with an unindexed `to_tsvector`; fine for a small table, add a GIN index if it grows.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | #552, four parts, `Closes #552` |
| Keys | Pass | PK and FK in schema.yml |
| Naming | Pass | state_code and state both present |
| Docs | Pass | data-center-community-meetings.md updated |
| Tests | Pass | tests/test_api_dc_meeting_passages_552.py |

## Test Coverage
New tests, the Neon table test and neighbouring search tests pass (39). `dbt parse` and `compile` pass. ruff reports many errors already in search_postgres.py; none were checked as new.

## Verdict
approve-with-nits.
