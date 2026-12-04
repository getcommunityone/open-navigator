---
pr: 1773
branch: fix/1760-home-card-one-count
title: "fix(home): the data center card states one count of meetings where officials sided against the public"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 32bd2d288cc62a7c4b8d59efea6ca4b33b93bb3e
verdict: approve
---

# PR Review: fix(home): the data center card states one count of meetings where officials sided against the public

## Summary

Automated review (#648) for PR #1773 on `fix/1760-home-card-one-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/officialsCount.test.ts`
- `web_app/src/components/home/officialsCount.ts`
- `web_app/src/utils/chartInsight.test.ts`
- `web_app/src/utils/chartInsight.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `32bd2d288cc6`.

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
