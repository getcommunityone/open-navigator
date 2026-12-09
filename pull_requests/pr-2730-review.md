---
pr: 2730
branch: feat/2717-topic-map-builder
title: "refactor(home): one props builder for every home topic map; the candidate card drills like the rest"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 55719c763dc120117e05410aaec79613bddeb9e4
verdict: approve
---

# PR Review: refactor(home): one props builder for every home topic map; the candidate card drills like the rest

## Summary

Automated review (#648) for PR #2730 on `feat/2717-topic-map-builder`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2717/after-homelessness-and-shelters-drilled.png`
- `pull_requests/assets/2717/after-homelessness-and-shelters-national.png`
- `pull_requests/assets/2717/after-jobs-and-workforce-drilled.png`
- `pull_requests/assets/2717/after-jobs-and-workforce-national.png`
- `pull_requests/assets/2717/before-homelessness-and-shelters-drilled.png`
- `pull_requests/assets/2717/before-homelessness-and-shelters-national.png`
- `pull_requests/assets/2717/before-jobs-and-workforce-drilled.png`
- `pull_requests/assets/2717/before-jobs-and-workforce-national.png`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeStoryMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/topicMapProps.test.tsx`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `55719c763dc1`.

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
