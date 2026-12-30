---
pr: 5692
branch: feat/5595-town-who-decides
title: "feat(town): the town page shows who decides, what the council decided by topic, and where taxes go"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 394b735cd1c02056574d1c51d2c0dfab0ab5068c
verdict: approve
---

# PR Review: feat(town): the town page shows who decides, what the council decided by topic, and where taxes go

## Summary

Automated review (#648) for PR #5692 on `feat/5595-town-who-decides`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/privacy_redaction.py`
- `api/routes/decision_browse.py`
- `api/routes/governing_bodies.py`
- `api/routes/lenses.py`
- `api/routes/local_finance.py`
- `api/routes/place_decision_topics.py`
- `tests/test_api_governing_bodies.py`
- `tests/test_api_place_decision_topics_5595.py`
- `web_app/src/api/decisions.ts`
- `web_app/src/api/governingBodies.ts`
- `web_app/src/api/localFinance.ts`
- `web_app/src/components/PhoneFold.tsx`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/bodies/MemberCards.tsx`
- `web_app/src/components/bodies/PlaceGovernance.tsx`
- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/components/place/DecisionTopics.tsx`
- `web_app/src/components/place/LatestMeetingsList.tsx`
- `web_app/src/components/place/LatestResults.tsx`
- `web_app/src/components/place/TownFollow.tsx`
- `web_app/src/components/place/TownLinks.tsx`
- `web_app/src/components/place/WhereTaxesGo.tsx`
- `web_app/src/components/place/WhoDecides.tsx`
- `web_app/src/components/place/townSections.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/governingBodies.ts`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/TownPublicSafety.tsx`
- `web_app/src/pages/town/YourTown.test.tsx`
- `web_app/src/pages/town/YourTown.tsx`
- `web_app/src/utils/dataExplorerPaths.test.ts`
- `web_app/src/utils/dataExplorerPaths.ts`
- `web_app/src/utils/decisionOutcome.ts`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `394b735cd1c0`.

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
