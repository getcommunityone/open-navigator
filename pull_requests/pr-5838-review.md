---
pr: 5838
branch: fix/5821-meeting-page-all-actions
title: "feat(web_app): a meeting's page lists everything it decided, with the votes (#5821)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 863095526dd40560f1b663548251671124f95d7b
verdict: approve
---

# PR Review: feat(web_app): a meeting's page lists everything it decided, with the votes (#5821)

## Summary

Automated review (#648) for PR #5838 on `fix/5821-meeting-page-all-actions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/meeting_actions.py`
- `api/routes/decisions.py`
- `api/routes/meetings.py`
- `dbt_project/models/marts/_schema_openpublica_vote_comment.yml`
- `dbt_project/models/marts/openpublica_meeting_vote.sql`
- `packages/llm/src/llm/votes/extract_votes.py`
- `packages/llm/tests/test_extract_votes.py`
- `pull_requests/pr-5838-review.md`
- `tests/test_api_meeting_other_actions_5821.py`
- `web_app/src/components/OpenPublicaSummary.order.test.ts`
- `web_app/src/components/OpenPublicaSummary.tsx`
- `web_app/src/components/record/MeetingDecisions.tsx`
- `web_app/src/components/record/OfficialDocuments.tsx`
- `web_app/src/components/record/RecordResult.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingDetail.test.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_docs/docs/development/meeting-page-decisions.md`
- `web_docs/docs/development/openpublica-votes-and-comments.md`
- `web_docs/docs/development/transcript-votes.md`

## CI Status

See the PR checks on `863095526dd4`.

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
