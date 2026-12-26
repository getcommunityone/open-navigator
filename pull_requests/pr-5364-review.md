---
pr: 5364
branch: feat/5360-restore-5206-screens
title: "feat(web_app): put the saved 5206 menus, header, footer and pages back"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 8253a22b50d79a29c0ddd12a690672b883823ce7
verdict: approve-with-nits
---

# PR Review: feat(web_app): put the saved 5206 menus, header, footer and pages back

## Summary

Automated review (#648) for PR #5364 on `feat/5360-restore-5206-screens`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/money_flow.py`
- `pull_requests/assets/new-layout/5360/atlanta.png`
- `pull_requests/assets/new-layout/5360/decision.png`
- `pull_requests/assets/new-layout/5360/home-town.png`
- `pull_requests/assets/new-layout/5360/home.png`
- `pull_requests/assets/new-layout/5360/meeting.png`
- `pull_requests/assets/new-layout/5360/search.png`
- `pull_requests/assets/new-layout/5360/stories.png`
- `pull_requests/assets/new-layout/5360/town.png`
- `pull_requests/assets/new-layout/5360/week.png`
- `web_app/e2e/home-link.check.mjs`
- `web_app/e2e/phone-place-header.check.mjs`
- `web_app/public/images/us-income-map.webp`
- `web_app/src/App.tsx`
- `web_app/src/api/meetings.ts`
- `web_app/src/api/shelters.ts`
- `web_app/src/components/DataExplorerLayout.tsx`
- `web_app/src/components/HeaderPlaceScope.test.tsx`
- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/LocationPickerDialog.test.tsx`
- `web_app/src/components/LocationPickerDialog.tsx`
- `web_app/src/components/PhoneNav.css`
- `web_app/src/components/PhoneNav.tsx`
- `web_app/src/components/PlaceScopeToggle.test.tsx`
- `web_app/src/components/PlaceScopeToggle.tsx`
- `web_app/src/components/ScrollToTop.tsx`
- `web_app/src/components/SiteFooter.test.tsx`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/TopicThingCount.tsx`
- `web_app/src/components/footerLinks.test.ts`
- `web_app/src/components/footerLinks.ts`
- `web_app/src/components/home/HomeAbout.tsx`
- `web_app/src/components/home/HomeDataStories.test.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeHero.test.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- …and 96 more

## CI Status

See the PR checks on `8253a22b50d7`.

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
