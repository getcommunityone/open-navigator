---
pr: 4592
branch: fix/4565-lists-home-release-review
title: "fix(web_app): list pages and home say what they show (release review lists-home) (#4565)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: bfcfb3c690b2eacfb36b6bade82559256d072915
verdict: approve
---

# PR Review: fix(web_app): list pages and home say what they show (release review lists-home) (#4565)

## Summary

Automated review (#648) for PR #4592 on `fix/4565-lists-home-release-review`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/recent_transcribed_meeting.odcs.yaml`
- `dbt_project/macros/meeting_title_terms.sql`
- `dbt_project/models/intermediate/_schema_int_not_a_meeting_recording.yml`
- `dbt_project/models/intermediate/int_not_a_meeting_recording.sql`
- `dbt_project/models/marts/_schema_recent_transcribed_meeting.yml`
- `dbt_project/models/marts/recent_transcribed_meeting.sql`
- `dbt_project/tests/assert_recent_transcribed_meeting_excludes_not_a_meeting.sql`
- `web_app/src/App.tsx`
- `web_app/src/components/home/HomeHero.test.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/components/search/SearchStart.test.tsx`
- `web_app/src/components/search/SearchStart.tsx`
- `web_app/src/data/exploreActionPhases.ts`
- `web_app/src/data/homeQuickNavFlyouts.tsx`
- `web_app/src/pages/Events.test.tsx`
- `web_app/src/pages/Events.tsx`
- `web_app/src/pages/NearHomePage.test.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/pages/Nonprofits.test.tsx`
- `web_app/src/pages/Nonprofits.tsx`
- `web_app/src/pages/PeopleFinder.test.tsx`
- `web_app/src/pages/PeopleFinder.tsx`
- `web_app/src/pages/WhoGovernsPage.test.tsx`
- `web_app/src/pages/WhoGovernsPage.tsx`
- `web_app/src/pages/town/YourTown.test.tsx`
- `web_app/src/pages/town/YourTown.tsx`
- `web_docs/docs/development/data-center-meeting-lean.md`
- `web_docs/docs/development/governing-bodies.md`
- `web_docs/docs/development/local-events.md`
- `web_docs/docs/development/whats-new-recent-meetings.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `bfcfb3c690b2`.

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
