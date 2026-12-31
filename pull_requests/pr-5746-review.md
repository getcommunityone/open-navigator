---
pr: 5746
branch: fix/5735-nightly-yt-jurisdiction-resolved
title: "fix(hosting): rebuild int_event_youtube__jurisdiction_resolved in topic_nightly (#5735)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 954c1fd33b67e200719f9251179ef1fd6e2d571a
verdict: approve
---

# PR Review: fix(hosting): rebuild int_event_youtube__jurisdiction_resolved in topic_nightly (#5735)

## Summary

Automated review (#648) for PR #5746 on `fix/5735-nightly-yt-jurisdiction-resolved`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_protected_after_drop_tags_1825.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `pull_requests/pr-5746-review.md`
- `web_docs/docs/development/nightly-rebuild-guard.md`

## CI Status

See the PR checks on `954c1fd33b67`.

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
