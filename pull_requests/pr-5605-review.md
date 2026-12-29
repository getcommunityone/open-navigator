---
pr: 5605
branch: feat/5601-find-your-town
title: "feat(town): My Town with no town is one box to find it, with Use my location"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 28eb8a745dba87f8d2ac132a435cf10b562b9305
verdict: approve
---

# PR Review: feat(town): My Town with no town is one box to find it, with Use my location

## Summary

Automated review (#648) for PR #5605 on `feat/5601-find-your-town`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/place/FindTown.tsx`
- `web_app/src/components/place/JustDecided.tsx`
- `web_app/src/components/place/SampleTown.tsx`
- `web_app/src/components/place/townFrontPage.test.tsx`
- `web_app/src/components/search/SearchPanel.tsx`
- `web_app/src/hooks/useSearchSuggestions.ts`
- `web_app/src/pages/howitworks/guides.tsx`
- `web_app/src/pages/town/YourTown.test.tsx`
- `web_app/src/pages/town/YourTown.tsx`
- `web_app/src/utils/devicePoint.ts`
- `web_app/src/utils/findYourTown.test.ts`
- `web_app/src/utils/findYourTown.ts`
- `web_docs/docs/development/your-town-pages.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `28eb8a745dba`.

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
