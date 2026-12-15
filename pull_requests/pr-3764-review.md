---
pr: 3764
branch: fix/3763-home-title-one-size
title: "fix(web_app): the home title keeps one size while its facts load (#3763)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: e4a0358bbbe0541bdb3a900e79ef186b77bd6015
verdict: approve
---

# PR Review: fix(web_app): the home title keeps one size while its facts load (#3763)

## Summary

Automated review (#648) for PR #3764 on `fix/3763-home-title-one-size`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/utils/heroTitle.test.ts`
- `web_app/src/utils/storyCaption.ts`

## CI Status

See the PR checks on `e4a0358bbbe0`.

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
