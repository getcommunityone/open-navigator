---
pr: 3306
branch: feat/3285-official-vote-tallies
title: "feat(map): Official votes show how officials voted \u2014 tally and who voted no (#3285)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 52cbadc7e31f82fead15e004b308f5a0bc7e5020
verdict: approve
---

# PR Review: feat(map): Official votes show how officials voted — tally and who voted no (#3285)

## Summary

Automated review (#648) for PR #3306 on `feat/3285-official-vote-tallies`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/contracts/openpublica_meeting_vote.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/VoteCard.test.tsx`
- `web_app/src/components/home/VoteCard.tsx`
- `web_app/src/components/home/compareLayers.test.ts`
- `web_app/src/components/home/compareLayers.ts`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/map-colour-rule.md`
- `web_docs/docs/development/topic-map-public-comment.md`

## CI Status

See the PR checks on `52cbadc7e31f`.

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

## Coordinator review

- Officials are public in their role, so serving their names in members_opposed is allowed (AGENTS.md Privacy). No private residents are added.
- A missing tally stays null and shows "Tally not recorded". Nothing is made up (No Fabricated Data).
- The API reads public only. The new public view is withheld from the Neon body list, like meeting_openpublica. ODCS and api.types are regenerated.
- Unanimous is warm grey, not green, so it does not read as a side. The key lists only the colours drawn.
- 839/839 home+stance after merging main; tsc clean; 14 API tests pass.
- Known gaps are in the PR body: thin tallies (#3299) and no read/OpenPublica dedup.

Verdict: **approve**. No blocking findings.
