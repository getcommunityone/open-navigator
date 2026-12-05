---
pr: 1883
branch: fix/1772-dc-national-state-sum
title: "fix(data-centers): the nation's counts leave out meetings with no state, so they are the states' sum"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: bc97fa726e11f4d78510033544778c5a5f6465b9
verdict: approve
---

# PR Review: fix(data-centers): the nation's counts leave out meetings with no state, so they are the states' sum

## Summary

Automated review (#648) for PR #1883 on `fix/1772-dc-national-state-sum`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/topic_caption_facts.py`
- `dbt_project/contracts/data_center_meeting_lean.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/models/marts/_schema_data_center_meeting_lean.yml`
- `dbt_project/models/marts/data_center_meeting_lean.sql`
- `tests/test_api_data_center_positions.py`
- `tests/test_api_topic_caption_facts.py`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `bc97fa726e11`.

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
