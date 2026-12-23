---
pr: 5111
branch: feat/4444-daily-new-videos
title: "feat(youtube): list new videos on every known channel once a day (#4444)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions, then coordinator (the authoring session; no separate reviewer)
head_sha: 977473ded7802bb85dbbc63603ce5df2ba8d9553
verdict: approve
---

# PR Review: feat(youtube): list new videos on every known channel once a day (#4444)

## Summary

Automated review (#648) for PR #5111 on `feat/4444-daily-new-videos`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/continuous.py`
- `packages/scrapers/systemd/youtube-new-videos.service`
- `packages/scrapers/systemd/youtube-new-videos.timer`
- `packages/scrapers/tests/test_youtube_continuous_4444.py`
- `web_docs/docs/development/youtube-continuous-crawl.md`

## CI Status

See the PR checks on `977473ded780`.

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

## Coordinator notes (2026-12-23)
- New captions stop when the next pass is due, meetings first. A test with 501 new videos fails without the change.
- Units: at most about 8,600 of 20,000 a day. One pass, no history listing.
- The unit starts from the jobs checkout, like `topic-nightly`. It has not run against YouTube yet, because another job holds the shared lock.
- Nit: a run that can't get the lock ends with code 75 and shows as failed until the next day.
