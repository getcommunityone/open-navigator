---
pr: 3832
branch: feat/3500-meeting-thumbnails
title: "feat(ingestion): capture one still frame per non-YouTube meeting recording"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: f98d9cd7bf06749ec1b507ab7ececaaeefb09db8
verdict: approve
---

# PR Review: feat(ingestion): capture one still frame per non-YouTube meeting recording

## Summary

Automated review (#648) for PR #3832 on `feat/3500-meeting-thumbnails`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/meetings/thumbnails.py`
- `packages/ingestion/tests/test_meeting_thumbnails_3500.py`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `f98d9cd7bf06`.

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
