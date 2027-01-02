---
pr: 6082
branch: feat/6079-allow-youth-public-meeting-reels
title: "feat(reels): allow official public-meeting clips of young speakers and add Pittsburg CA and Hillsboro OR reels"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: b60e5aa8b1d805744e602cd0feedff6c143995e4
verdict: approve
---

# PR Review: feat(reels): allow official public-meeting clips of young speakers and add Pittsburg CA and Hillsboro OR reels

## Summary

Automated review (#648) for PR #6082 on `feat/6079-allow-youth-public-meeting-reels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `dbt_project/models/marts/reel.sql`
- `dbt_project/models/marts/reel_topic.sql`
- `dbt_project/seeds/_schema_curated_viral_reel_seed.yml`
- `dbt_project/seeds/curated_viral_reel_seed.csv`
- `pull_requests/pr-6082-review.md`
- `tests/test_api_reels_viral_5959.py`
- `web_app/src/components/home/HomeViral.test.tsx`
- `web_app/src/components/home/HomeViral.tsx`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `b60e5aa8b1d8`.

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
