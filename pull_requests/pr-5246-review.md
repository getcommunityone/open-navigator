---
pr: 5246
branch: fix/5243-layout-step-1-bugs
title: "fix(web): repair the step 1 layout bugs across town, search, bills and news pages"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: d07a063d90dd4fd979e7498fbf7840294195bc74
verdict: approve-with-nits
---

# PR Review: fix(web): repair the step 1 layout bugs across town, search, bills and news pages

## Summary

Automated review (#648) for PR #5246 on `fix/5243-layout-step-1-bugs`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.gitattributes`
- `api/routes/bills_neon.py`
- `api/routes/browse.py`
- `api/routes/trending.py`
- `dbt_project/macros/headline_names_other_state.sql`
- `dbt_project/models/marts/news_item_jurisdiction.sql`
- `dbt_project/models/marts/place_local_news.sql`
- `dbt_project/models/marts/topic_legislation_bill.sql`
- `pull_requests/assets/new-layout/5243/browse-menus.png`
- `pull_requests/assets/new-layout/5243/causes.png`
- `pull_requests/assets/new-layout/5243/coming-up.png`
- `pull_requests/assets/new-layout/5243/get-help.png`
- `pull_requests/assets/new-layout/5243/leaders.png`
- `pull_requests/assets/new-layout/5243/policy-map.png`
- `pull_requests/assets/new-layout/5243/scorecard.png`
- `pull_requests/assets/new-layout/5243/week.png`
- `tests/db/test_layout_step_1_bugs_5243.py`
- `tests/test_api_browse_scope_5243.py`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/USMap.tsx`
- `web_app/src/components/place/TownComingUp.test.tsx`
- `web_app/src/components/place/TownComingUp.tsx`
- `web_app/src/components/search/SearchBrowse.test.tsx`
- `web_app/src/components/search/SearchBrowse.tsx`
- `web_app/src/data/exploreActionPhases.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/DataExplorerScorecardPage.tsx`
- `web_app/src/pages/DecisionDetail.tsx`
- `web_app/src/pages/Explore.test.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/MeetingDocuments.test.ts`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_app/src/pages/PeopleFinder.test.tsx`
- `web_app/src/pages/PeopleFinder.tsx`
- `web_app/src/pages/PolicyMap.tsx`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_app/src/utils/dataExplorerScorecardHelpers.test.ts`
- `web_app/src/utils/dataExplorerScorecardHelpers.ts`
- `web_docs/docs/development/design-system-decisions.md`
- …and 1 more

## CI Status

See the PR checks on `d07a063d90dd`.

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
