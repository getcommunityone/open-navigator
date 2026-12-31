---
pr: 5872
branch: fix/5728-archive-catalog-wrong-answer
title: "fix(ingestion): an archive.org page that answers another query is not saved"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: e7cce4d4a63cba04c3bdbeacad517b32817ff52f
verdict: approve
---

# PR Review: fix(ingestion): an archive.org page that answers another query is not saved

## Summary

Automated review (#648) for PR #5872 on `fix/5728-archive-catalog-wrong-answer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/internet_archive/catalog.py`
- `packages/ingestion/tests/test_internet_archive_wrong_answer_5728.py`
- `web_docs/docs/development/internet-archive-community-media.md`

## CI Status

See the PR checks on `e7cce4d4a63c`.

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
