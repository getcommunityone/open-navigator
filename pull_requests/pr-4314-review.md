---
pr: 4314
branch: docs/4310-nonprofit-neutrality
title: "docs(agents): nonprofit law and neutrality rules: information and research only, no positions"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions, coordinator
head_sha: 9e96a8fee183374f39f7c3587d7c3db5771138ba
verdict: approve-with-nits
---

# PR Review: docs(agents): nonprofit law and neutrality rules: information and research only, no positions

## Summary

Automated review (#648) for PR #4314 on `docs/4310-nonprofit-neutrality`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/review-rubric.md`
- `AGENTS.md`
- `web_docs/docs/development/nonprofit-law-and-neutrality.md`

## CI Status

See the PR checks on `9e96a8fee183`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.
- Coordinator read: the lobbying rules match 26 CFR 56.4911-2 as of 2026-12-15, and the other rows match the linked IRS and
  California pages. The page says it is not legal advice and lists four questions for a lawyer.
- The rule is stricter than the law on legislation (no position at all), and the page says so.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

- The notice line is required on new and changed pages only. Existing pages are not audited here; the one gap found is #4313.

## Verdict

**approve-with-nits**
