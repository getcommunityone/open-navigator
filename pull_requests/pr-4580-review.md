---
pr: 4580
branch: fix/4576-town-weekly-coming-up-header
title: "fix(town): Our Town Weekly and town pages show fresh Coming up, no empty sections, and the page's town in the header (#4576)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 74d66e3dc66c541da90b6b323e0f92f0e6cf9852
verdict: approve
---

# PR Review: fix(town): Our Town Weekly and town pages show fresh Coming up, no empty sections, and the page's town in the header (#4576)

## Summary

Automated review (#648) for PR #4580 on `fix/4576-town-weekly-coming-up-header`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/NewsletterSignup.test.tsx`
- `web_app/src/components/NewsletterSignup.tsx`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.test.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/components/place/TownComingUp.test.tsx`
- `web_app/src/components/place/TownComingUp.tsx`
- `web_app/src/components/place/TownFollow.tsx`
- `web_app/src/hooks/useTownComingUp.ts`
- `web_app/src/pages/DataCenters.test.tsx`
- `web_app/src/pages/DataCenters.tsx`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/YourTown.test.tsx`
- `web_app/src/pages/town/YourTown.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_app/src/utils/homeOutcomes.test.ts`
- `web_app/src/utils/homeOutcomes.ts`
- `web_app/src/utils/townFront.ts`
- `web_docs/docs/development/data-center-jobs.md`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/development/weekly-edition-design.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `74d66e3dc66c`.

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
