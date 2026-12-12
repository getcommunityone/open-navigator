---
pr: 3291
branch: fix/1700-registry-no-link
title: "fix(stories): the US Data Center Registry is named, never linked (#1700)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: b8141ec5fb7eebf00a9c52a9ca1e2feb0dde84d5
verdict: approve
---

# PR Review: fix(stories): the US Data Center Registry is named, never linked (#1700)

## Summary

Automated review (#648) for PR #3291 on `fix/1700-registry-no-link`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_app/src/utils/siteTimeline.test.ts`
- `web_app/src/utils/siteTimeline.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `b8141ec5fb7e`.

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

- Applies the owner's 2026-12-11 answer on #1700 in the one place it was designed to go (NO_LINK_HOSTS); the Sites credit is plain text. The source is still named, so CC BY attribution stands.
- Test added; 545/545 site and stance tests; tsc clean; both docs record the decision.

Verdict: **approve**. No blocking findings.
