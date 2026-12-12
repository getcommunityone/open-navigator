---
pr: 3293
branch: fix/3286-speakers-not-meetings
title: "fix(home): public comment row counts people who spoke, not meetings (#3286)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 30d9ec0d04f5085718e3644574a256b013aa26e3
verdict: approve
---

# PR Review: fix(home): public comment row counts people who spoke, not meetings (#3286)

## Summary

Automated review (#648) for PR #3293 on `fix/3286-speakers-not-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/SidesKpiRow.test.tsx`
- `web_app/src/components/home/SidesKpiRow.tsx`
- `web_app/src/components/home/questionReads.ts`
- `web_docs/docs/development/topic-map-public-comment.md`

## CI Status

See the PR checks on `30d9ec0d04f5`.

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

- The counts come from the API's own public_speakers_for/against, already served per question. A missing count shows a dash, never a made-up 0 (No Fabricated Data). A plain count, not a trend (CLAUDE.md).
- Plain words up front, with the measure behind the ⓘ (AGENTS.md #2708). The ⓘ states the per-meeting double count and that the colours are meeting-based.
- 828/828 home+stance; tsc clean; doc updated. The OpenPublica follow-up is filed as #3294.

Verdict: **approve**. No blocking findings.
