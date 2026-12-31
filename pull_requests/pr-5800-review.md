---
pr: 5800
branch: fix/5798-home-signed-in
title: "fix(web_app): signed-in Home has one row of filters and no dead-end meetings card (#5798)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 240a0c8e67d138b265147c4de04686b86754c366
verdict: approve
---

# PR Review: fix(web_app): signed-in Home has one row of filters and no dead-end meetings card (#5798)

## Summary

Automated review (#648) for PR #5800 on `fix/5798-home-signed-in`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/feed/HomeFeed.tsx`
- `web_app/src/components/feed/NextMeetings.test.tsx`
- `web_app/src/components/feed/NextMeetings.tsx`
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_docs/docs/development/home-decisions-first.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `240a0c8e67d1`.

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
