---
pr: 5213
branch: fix/5158-story-sound-switch
title: "fix(stories): add StorySoundToggle on story bar for signed-out readers"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: eaa3a3a38db276fe54731581b390d65888c18e5e
verdict: approve
---

# PR Review: fix(stories): add StorySoundToggle on story bar for signed-out readers

## Summary

Automated review (#648) for PR #5213 on `fix/5158-story-sound-switch`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/StorySoundToggle.test.tsx`
- `web_app/src/components/stance/StorySoundToggle.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/Settings.tsx`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `eaa3a3a38db2`.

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
