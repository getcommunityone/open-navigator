---
pr: 1504
branch: feat/1502-public-meeting-vendors
title: "feat(scrapers): read government meeting archives on the major vendors"
author: jcbowyer
reviewed_at: 2026-11-28
reviewer: github-actions
head_sha: 517a78493b5a22bf1375113bf571545a1442555c
verdict: approve
---

# PR Review: feat(scrapers): read government meeting archives on the major vendors

## Summary

Automated review (#648) for PR #1504 on `feat/1502-public-meeting-vendors`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/review-rubric.md`
- `AGENTS.md`
- `packages/scrapers/src/scrapers/discovery/data_center_agenda_scoreboard.py`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/src/scrapers/platforms/discover.py`
- `packages/scrapers/src/scrapers/platforms/granicus.py`
- `packages/scrapers/src/scrapers/platforms/http.py`
- `packages/scrapers/src/scrapers/platforms/public_portals.py`
- `packages/scrapers/src/scrapers/platforms/public_video.py`
- `packages/scrapers/src/scrapers/platforms/run.py`
- `packages/scrapers/tests/test_platforms.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/florida-meeting-coverage.md`
- `web_docs/docs/development/meeting-platform-readers.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `517a78493b5a`.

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
