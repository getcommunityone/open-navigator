---
pr: 5991
branch: fix/5989-clip-starts
title: "fix(reels): clips start where their item is really discussed, and a guessed start is not shown (#5989)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 50d413f95583133e21f80ea4d920d188d9bc9017
verdict: approve
---

# PR Review: fix(reels): clips start where their item is really discussed, and a guessed start is not shown (#5989)

## Summary

Automated review (#648) for PR #5991 on `fix/5989-clip-starts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/decision_clip.odcs.yaml`
- `dbt_project/macros/decision_spoken_start.sql`
- `dbt_project/models/intermediate/_schema_int_decision_recording_line.yml`
- `dbt_project/models/intermediate/_schema_int_decision_spoken_start.yml`
- `dbt_project/models/intermediate/int_decision_recording_line.sql`
- `dbt_project/models/intermediate/int_decision_spoken_start.sql`
- `dbt_project/models/marts/_schema_decision_clip.yml`
- `dbt_project/models/marts/decision_clip.sql`
- `dbt_project/tests/assert_decision_clip_is_safe_to_play_5432.sql`
- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/tests/test_privacy_trade_names_5989.py`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/scrapers/src/scrapers/youtube/fetch_localview_captions.py`
- `packages/scrapers/tests/test_fetch_localview_captions_3034.py`
- `pull_requests/pr-5991-review.md`
- `web_app/src/components/reels/SaidInClip.test.tsx`
- `web_app/src/components/reels/clipWords.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `50d413f95583`.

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
