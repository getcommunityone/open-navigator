---
pr: 2084
branch: fix/2083-nightly-attribution-repair
title: "fix(nightly): re-apply reviewed YouTube attribution after every catalog run"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: d171a9e60ed38eecba5d11485d64d7a5f575278f
verdict: approve
---

# PR Review: fix(nightly): re-apply reviewed YouTube attribution after every catalog run

## Summary

Automated review (#648) for PR #2084 on `fix/2083-nightly-attribution-repair`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `web_docs/docs/development/nightly-crawl.md`

## CI Status

See the PR checks on `d171a9e60ed3`.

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
