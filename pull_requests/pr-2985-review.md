---
pr: 2985
branch: fix/2984-publish-dc-openpublica-comment
title: "fix(data-centers): publish data_center_openpublica_comment to local public so the story and map count Open Publica comments"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (manual read of the full diff) and github-actions
head_sha: bb213d1c4ae466eb8cc0243a3b47c422ea41f12b
verdict: approve-with-nits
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

## Coordinator read (manual)
- **Scans:** no secrets; no numbers in a served path (the figures are in the PR body and docs, measured locally); the
  served table has no name or text column; nothing deleted. Neon gets `where false`, so nothing new leaves the machine.
- **Correctness:** the three macro entries mirror `meeting_openpublica` (launch-state filter, served list, Neon body).
  Locally the view exists and the caption-facts endpoint returns 6,005 comments at 576 governments.
- **Contracts:** ODCS/ODPS regenerated; `pytest packages/datamodels/tests` 38 passed.
- 🔵 Nit: no test asserts the Neon body stays empty; it follows the existing `meeting_openpublica` pattern, which has
  none either.

## Verdict

**approve-with-nits**
