---
pr: 2448
branch: fix/2447-two-phrase-rule
title: "fix(topics): jobs and health care count a meeting only when two phrases match"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: cf4203d90087622d71e3af1a362602d2aee531d8
verdict: approve
---

# PR Review: fix(topics): jobs and health care count a meeting only when two phrases match

## Summary

Automated review (#648) for PR #2448 on `fix/2447-two-phrase-rule`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_transcript_keyword_topic.sql`
- `dbt_project/seeds/curated_topic_link_rule.csv`
- `dbt_project/seeds/schema.yml`
- `web_docs/docs/development/topic-activation.md`

## CI Status

See the PR checks on `cf4203d90087`.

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
