---
pr: 6032
branch: docs/6025-erd-cross-area-links
title: "docs(erd): draw the links between areas, and call governments governments (#6025)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: ca7c1b4db10a43268d7a797502d2f4906ae5f613
verdict: approve-with-nits
---

# PR Review: docs(erd): draw the links between areas, and call governments governments (#6025)

## Summary

Automated review (#648) for PR #6032 on `docs/6025-erd-cross-area-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/erd/src/erd/__main__.py`
- `packages/erd/src/erd/dbt_model.py`
- `packages/erd/src/erd/dictionary.py`
- `packages/erd/tests/test_erd.py`
- `pull_requests/pr-6032-review.md`
- `web_docs/docs/data-sources/marts-erd.md`
- `web_docs/static/img/erd/marts_bills_and_elections_entity.drawio`
- `web_docs/static/img/erd/marts_bills_and_elections_entity.png`
- `web_docs/static/img/erd/marts_bills_and_elections_full.drawio`
- `web_docs/static/img/erd/marts_bills_and_elections_full.png`
- `web_docs/static/img/erd/marts_bills_and_policy_entity.drawio`
- `web_docs/static/img/erd/marts_bills_and_policy_entity.png`
- `web_docs/static/img/erd/marts_bills_and_policy_full.drawio`
- `web_docs/static/img/erd/marts_bills_and_policy_full.png`
- `web_docs/static/img/erd/marts_browse_and_reports_entity.drawio`
- `web_docs/static/img/erd/marts_browse_and_reports_entity.png`
- `web_docs/static/img/erd/marts_browse_and_reports_full.drawio`
- `web_docs/static/img/erd/marts_browse_and_reports_full.png`
- `web_docs/static/img/erd/marts_data_centers_entity.drawio`
- `web_docs/static/img/erd/marts_data_centers_entity.png`
- `web_docs/static/img/erd/marts_data_centers_full.drawio`
- `web_docs/static/img/erd/marts_data_centers_full.png`
- `web_docs/static/img/erd/marts_decisions_and_what_was_said_entity.drawio`
- `web_docs/static/img/erd/marts_decisions_and_what_was_said_entity.png`
- `web_docs/static/img/erd/marts_decisions_and_what_was_said_full.drawio`
- `web_docs/static/img/erd/marts_decisions_and_what_was_said_full.png`
- `web_docs/static/img/erd/marts_elections_entity.drawio`
- `web_docs/static/img/erd/marts_elections_entity.png`
- `web_docs/static/img/erd/marts_elections_full.drawio`
- `web_docs/static/img/erd/marts_elections_full.png`
- `web_docs/static/img/erd/marts_events_and_meetings_entity.drawio`
- `web_docs/static/img/erd/marts_events_and_meetings_entity.png`
- `web_docs/static/img/erd/marts_events_and_meetings_full.drawio`
- `web_docs/static/img/erd/marts_events_and_meetings_full.png`
- `web_docs/static/img/erd/marts_governments_entity.drawio`
- `web_docs/static/img/erd/marts_governments_entity.png`
- `web_docs/static/img/erd/marts_governments_full.drawio`
- `web_docs/static/img/erd/marts_governments_full.png`
- `web_docs/static/img/erd/marts_grants_and_public_money_entity.drawio`
- `web_docs/static/img/erd/marts_grants_and_public_money_entity.png`
- …and 42 more

## CI Status

See the PR checks on `ca7c1b4db10a`.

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

**approve-with-nits**
