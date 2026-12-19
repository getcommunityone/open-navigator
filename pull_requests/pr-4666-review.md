---
pr: 4666
branch: fix/4582-topic-nightly-timer
title: "fix(hosting): tag new transcripts with topics every morning (#4582)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 7f856b0487db190c5f047f0878060d2c5cd87503
verdict: approve
---

# PR Review: fix(hosting): tag new transcripts with topics every morning (#4582)

## Summary

Automated review (#648) for PR #4666 on `fix/4582-topic-nightly-timer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `Makefile`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/topic_link_sync.sql`
- `dbt_project/tests/assert_keyword_scan_covers_every_transcript.sql`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/systemd/topic-nightly.service`
- `packages/hosting/systemd/topic-nightly.timer`
- `packages/hosting/tests/test_protected_after_drop_tags_1825.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `web_docs/docs/development/bronze-rebuild-plan-2026-11-30.md`
- `web_docs/docs/development/nightly-rebuild-guard.md`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `7f856b0487db`.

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
