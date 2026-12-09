---
pr: 2889
branch: fix/2886-pins-visible
title: "fix(map): teardrop pins on the street drill and bigger marks on the state map, so sites are easy to see"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 12968a769b30150b277dbf2caa15f55245513e11
verdict: approve
---

# PR Review: fix(map): teardrop pins on the street drill and bigger marks on the state map, so sites are easy to see

## Summary

Automated review (#648) for PR #2889 on `fix/2886-pins-visible`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/locations-drill.check.mjs`
- `web_app/src/components/stance/SiteMarks.tsx`
- `web_app/src/components/stance/SiteStreetMap.tsx`
- `web_app/src/components/stance/siteMark.test.tsx`
- `web_app/src/components/stance/siteStreet.test.ts`
- `web_app/src/components/stance/siteStreet.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `12968a769b30`.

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
