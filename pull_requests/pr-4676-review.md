---
pr: 4676
branch: fix/3064-speaker-role-ui-more
title: "fix(ui): show speaker_role when speaker name is absent"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 4379b5ad36099b750f7f3011df9b695f418fc86e
verdict: approve
---

# PR Review: fix(ui): show speaker_role when speaker name is absent

## Summary

Automated review (#648) for PR #4676 on `fix/3064-speaker-role-ui-more`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/CitationLink.test.tsx`
- `web_app/src/components/CitationLink.tsx`
- `web_app/src/components/stance/TopicRecordCards.test.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/saidCards.test.ts`
- `web_app/src/utils/saidCards.ts`
- `web_app/src/utils/stanceGame.test.ts`
- `web_app/src/utils/stanceGame.ts`
- `web_docs/docs/development/speaker-names-from-self-introductions.md`

## CI Status

See the PR checks on `4379b5ad3609`.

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
