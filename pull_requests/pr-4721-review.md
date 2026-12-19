---
pr: 4721
branch: fix/559-decision-media-anchor-window
title: "fix(llm): read each decision's discussion window from a staging model and ask the lite prompt for it"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: AI agent (overnight worker), written review, not a GitHub approval
verdict: approve-with-nits
---

# PR Review: discussion window staging model (#559)

## Summary
Adds `stg_decision_media_anchor` (one row per meeting and decision, window both set or both null), points
`decision_company_mention` at it, and makes the lite prompt ask for `media_anchor`. The cause of the missing
windows is stated in the governed page. Scans (secrets, fabricated data, personal data, destructive changes): no hits.
Neutrality/privacy rules do not apply (no served wording changed).

## Findings
### 🔴 Blocking
None.

### 🟡 Important
None.

### Nits
- The new view was not built in the warehouse (another dbt build held the guard); the compiled SQL was run
  read-only instead. The owner builds it with the next dbt run, before `decision_company_mention` is rebuilt.
- The 172,800-second cap is a judgement call; it only drops values that cannot be times in a recording.
- Windows will stay rare until data center meetings are re-read with the lite prompt (paid; owner's decision).

## Verification
`dbt parse`/`compile` pass; 3 unit tests of `decision_company_mention` pass; 3 new prompt tests pass; ruff clean.
