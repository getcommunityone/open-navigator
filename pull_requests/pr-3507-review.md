---
pr: 3507
branch: fix/3472-decision-place
title: "fix(dbt): decisions take their government from the meeting, most specific first (#3472)"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 244bd86df5fd68f80271b07fe8e791f0b4f6cdbb
verdict: approve
---

# PR Review: fix(dbt): decisions take their government from the meeting, most specific first (#3472)

## Summary

Automated review (#648) for PR #3507 on `fix/3472-decision-place`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/item_interestingness.odcs.yaml`
- `dbt_project/macros/meeting_jurisdiction_label.sql`
- `dbt_project/models/intermediate/_schema_int_civic.yml`
- `dbt_project/models/intermediate/int_civic__decision_place.sql`
- `dbt_project/models/intermediate/int_civic__item_signals.sql`
- `dbt_project/models/marts/_schema_decision_place_review.yml`
- `dbt_project/models/marts/_schema_item_interestingness.yml`
- `dbt_project/models/marts/decision_place_review.sql`
- `dbt_project/models/marts/item_interestingness.sql`
- `dbt_project/models/marts/meeting_video_jurisdiction.sql`
- `dbt_project/tests/assert_item_interestingness_jurisdiction_unmatched_share.sql`
- `pull_requests/pr-3507-review.md`
- `tests/db/test_decision_place_3472.py`
- `tests/db/test_item_signals_money_plausibility_1622.py`
- `web_docs/docs/development/bronze-rebuild-plan-2026-11-30.md`
- `web_docs/docs/development/jurisdiction-name-matching.md`

## CI Status

See the PR checks on `244bd86df5fd`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
