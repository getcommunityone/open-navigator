---
pr: 5828
branch: fix/5822-case-numbers-and-last-names
title: "fix(privacy): keep case numbers whole, and shorten a resident's last name used alone (#5822)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 8958c54d2bb315747c06082ecbb12ff80e92cb6a
verdict: approve
---

# PR Review: fix(privacy): keep case numbers whole, and shorten a resident's last name used alone (#5822)

## Summary

Automated review (#648) for PR #5828 on `fix/5822-case-numbers-and-last-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/tests/test_privacy_last_name_alone_5822.py`
- `web_docs/docs/development/people-claim-and-privacy.md`

## CI Status

See the PR checks on `8958c54d2bb3`.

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
