---
pr: 2755
branch: chore/2742-nightly-quoted-captions
title: "chore(nightly): fetch captions for newly quoted videos and re-cut start times"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 620eb59b34bdb24add043a66762ed0c6131de903
verdict: approve
---

# PR Review: chore(nightly): fetch captions for newly quoted videos and re-cut start times

## Summary

Automated review (#648) for PR #2755 on `chore/2742-nightly-quoted-captions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `dbt_project/macros/recut_start_seconds.sql`
- `web_docs/docs/development/quote-start-times.md`

## CI Status

See the PR checks on `620eb59b34bd`.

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
