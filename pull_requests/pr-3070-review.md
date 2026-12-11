---
pr: 3070
branch: feat/3051-survey-page-links
title: "feat(scrapers): meeting-source survey also saves officials, boards and legislation page links"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions bot, then coordinator (read page_links.py and the write path; ran a real 2-government --apply)
head_sha: cf8dc66ec971d57bce386a79dcd6e6f072c4d219
verdict: approve
---

# PR Review: feat(scrapers): meeting-source survey also saves officials, boards and legislation page links

## Summary

Automated review (#648) for PR #3070 on `feat/3051-survey-page-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/page_links.py`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/tests/test_survey_meeting_sources.py`
- `web_docs/docs/development/data-center-meeting-sources.md`

## CI Status

See the PR checks on `cf8dc66ec971`.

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
- Coordinator: link kinds are regex rules, so some misreadings will remain. The RI/DE dry run's language-switch, publisher-documents, map and committee misreadings are fixed and tested in cf8dc66ec. The first full run's `_links.csv` should be sampled per kind before #3052–#3054 read the pages.
- Coordinator: the link replace is scoped to the batch's governments in one transaction, the same pattern as the meeting-source table. A real `--apply` on 2 DE governments created the table with its PK and kind CHECK and saved 3 links.


None from automated heuristics.

## Verdict

**approve**
