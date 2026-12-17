---
pr: 4280
branch: fix/4275-pale-text
title: "fix(a11y): make pale text on record and browse pages readable"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 7c94baf6455bf059865897ea3b481a45f4bf3d1c
verdict: approve-with-nits
---

# PR Review: fix(a11y): make pale text on record and browse pages readable

## Summary

Automated review (#648) for PR #4280 on `fix/4275-pale-text`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-4280-review.md`
- `web_app/src/components/AddressLookup.tsx`
- `web_app/src/components/AddressLookup.tsx.tmp.668577.74a6cf98913b`
- `web_app/src/components/AnalysisProvenance.tsx`
- `web_app/src/components/CensusMetricBrowserPanel.tsx`
- `web_app/src/components/DecisionCardList.tsx`
- `web_app/src/components/DocumentViewer.tsx`
- `web_app/src/components/FollowTheMoney.tsx`
- `web_app/src/components/HomeMoneyAndSnapshot.tsx`
- `web_app/src/components/MeetingCardList.tsx`
- `web_app/src/components/MeetingPlayer.tsx`
- `web_app/src/components/MoneyGameModal.tsx`
- `web_app/src/components/OpenPublicaTranscript.tsx`
- `web_app/src/components/PlaceClusterMap.tsx`
- `web_app/src/components/RegistrationModal.tsx`
- `web_app/src/components/SpeakerTurnTranscript.tsx`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/TopicMeetingList.tsx`
- `web_app/src/components/WhereTheMoneyGoes.tsx`
- `web_app/src/components/bills/MeetingBillLinks.tsx`
- `web_app/src/components/bodies/WhoGoverns.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.css`
- `web_app/src/components/settings/SettingsFollowing.tsx`
- `web_app/src/lib/speakers.ts`
- `web_app/src/pages/BillDetail.tsx`
- `web_app/src/pages/BrowseCauses.tsx`
- `web_app/src/pages/BrowseTopics.tsx`
- `web_app/src/pages/DataCenters.tsx`
- `web_app/src/pages/DecisionDetail.tsx`
- `web_app/src/pages/Efile990Viewer.tsx`
- `web_app/src/pages/EventBillDetail.tsx`
- `web_app/src/pages/Explore.tsx`
- `web_app/src/pages/GrantDetail.tsx`
- `web_app/src/pages/JurisdictionsSearch.tsx`
- `web_app/src/pages/MeetingCompare.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/MoneyTalk.tsx`
- `web_app/src/pages/NotFound.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- `web_app/src/pages/PeopleFinder.tsx`
- …and 7 more

## CI Status

See the PR checks on `7c94baf6455b`.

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
