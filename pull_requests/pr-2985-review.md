---
pr: 2985
branch: fix/2984-publish-dc-openpublica-comment
title: "fix(data-centers): publish data_center_openpublica_comment to local public so the story and map count Open Publica comments"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: bb213d1c4ae466eb8cc0243a3b47c422ea41f12b
verdict: approve
---

# PR Review: fix(data-centers): publish data_center_openpublica_comment to local public so the story and map count Open Publica comments

## Summary

Automated review (#648) for PR #2985 on `fix/2984-publish-dc-openpublica-comment`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/data_center_openpublica_comment.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `web_docs/docs/development/data-center-who-spoke-up.md`

## CI Status

See the PR checks on `bb213d1c4ae4`.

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
