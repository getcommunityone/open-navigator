---
pr: 5331
branch: fix/5303-topic-sites-other-states-and-saved-town
title: "fix(web_app): use national scope for Other states and saved town on town pages (#5303)"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 0638e35ba647f82b34a4a323eb47a2e93c0a0a80
verdict: approve
---

# PR Review: fix(web_app): use national scope for Other states and saved town on town pages (#5303)

## Summary

Automated review (#648) for PR #5331 on `fix/5303-topic-sites-other-states-and-saved-town`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/topic-site/TopicSiteFrame.test.tsx`
- `web_app/src/components/topic-site/TopicSiteFrame.tsx`
- `web_app/src/components/topic-site/TopicSitePage.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/pages/TopicStorySite.test.tsx`
- `web_app/src/topicSites/topicSites.test.ts`
- `web_app/src/topicSites/topicSites.ts`
- `web_docs/docs/development/topic-sites.md`

## CI Status

See the PR checks on `0638e35ba647`.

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
