---
pr: 1755
branch: feat/1682-gdelt-resume-nightly
title: "feat(ingestion): the GDELT loader resumes from its file log and runs nightly"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 52f2cb39cd6bfbaf5408300c31f61eb8b655eb12
verdict: approve
---

# PR Review: feat(ingestion): the GDELT loader resumes from its file log and runs nightly

## Summary

Automated review (#648) for PR #1755 on `feat/1682-gdelt-resume-nightly`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `packages/ingestion/src/ingestion/news/gdelt_gkg.py`
- `packages/ingestion/src/ingestion/news/store.py`
- `packages/ingestion/tests/test_news_gdelt_resume.py`
- `web_docs/docs/development/news-podcast-linking-design.md`
- `web_docs/docs/development/nightly-crawl.md`

## CI Status

See the PR checks on `52f2cb39cd6b`.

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
