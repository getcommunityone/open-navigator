---
pr: 4266
branch: feat/4257-plain-names
title: "feat(web_app): use plain names for the site's sections"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 0cd8ec5c1a766777eb5f7c29e62386d993717207
verdict: approve-with-nits
---

# PR Review: feat(web_app): use plain names for the site's sections

## Summary

Automated review (#648) for PR #4266 on `feat/4257-plain-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/decision_browse.py`
- `api/routes/lenses.py`
- `web_app/e2e/home-cold.check.mjs`
- `web_app/e2e/story-flow.check.mjs`
- `web_app/index.html`
- `web_app/src/App.tsx`
- `web_app/src/components/DataExplorerLayout.tsx`
- `web_app/src/components/DecisionCardList.tsx`
- `web_app/src/components/HomeMoneyAndSnapshot.tsx`
- `web_app/src/components/MoneyGameModal.tsx`
- `web_app/src/components/MoneyMovesTeaser.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/footerLinks.ts`
- `web_app/src/components/place/GetHelpHere.test.tsx`
- `web_app/src/components/place/GetHelpHere.tsx`
- `web_app/src/components/place/MeetingHighlights.tsx`
- `web_app/src/components/search/SearchBrowse.tsx`
- `web_app/src/components/stance/PositionsBlock.tsx`
- `web_app/src/data/seo/routes.json`
- `web_app/src/hooks/useTopicReading.tsx`
- `web_app/src/lib/pageClose.ts`
- `web_app/src/pages/BrowseAllTopics.tsx`
- `web_app/src/pages/BrowseCauses.tsx`
- `web_app/src/pages/BrowseTopics.tsx`
- `web_app/src/pages/DataExplorerScorecardPage.tsx`
- `web_app/src/pages/NotFound.tsx`
- `web_app/src/pages/PolicyQuestionPage.tsx`
- `web_app/src/pages/PolicyQuestionsPage.tsx`
- `web_app/src/pages/Settings.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/pages/WhereTownsStand.tsx`
- `web_app/src/pages/howitworks/guides.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownSections.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/dataStory.test.ts`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/homeTopicTiles.ts`
- …and 11 more

## CI Status

See the PR checks on `0cd8ec5c1a76`.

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
