---
pr: 5341
branch: feat/5340-home-one-page
title: "feat(web_app): home is one scrolling page with a section menu"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: bbfb09190e9d792f939f5767e528c3d832953219
verdict: approve-with-nits
---

# PR Review: feat(web_app): home is one scrolling page with a section menu

## Summary

Automated review (#648) for PR #5341 on `feat/5340-home-one-page`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `api/tests/test_meeting_lead_decision_5340.py`
- `pull_requests/pr-5341-review.md`
- `web_app/e2e/home-link.check.mjs`
- `web_app/src/App.tsx`
- `web_app/src/api/meetings.ts`
- `web_app/src/components/HeaderPlaceScope.test.tsx`
- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/PhoneNav.tsx`
- `web_app/src/components/PlaceScopeToggle.test.tsx`
- `web_app/src/components/PlaceScopeToggle.tsx`
- `web_app/src/components/ScrollToTop.tsx`
- `web_app/src/components/SiteFooter.test.tsx`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/footerLinks.test.ts`
- `web_app/src/components/footerLinks.ts`
- `web_app/src/components/home/HomeAbout.tsx`
- `web_app/src/components/home/HomeHero.test.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/components/place/MeetingHighlights.tsx`
- `web_app/src/components/place/MeetingStoryCard.tsx`
- `web_app/src/components/search/AllResults.tsx`
- `web_app/src/components/search/EmbeddedSearchSection.test.tsx`
- `web_app/src/components/search/SearchBrowse.tsx`
- `web_app/src/components/search/SearchSection.test.tsx`
- `web_app/src/components/search/SearchSection.tsx`
- `web_app/src/components/search/SearchStart.test.tsx`
- `web_app/src/components/search/SearchStart.tsx`
- `web_app/src/data/oldPageRedirects.test.tsx`
- `web_app/src/data/oldPageRedirects.ts`
- `web_app/src/hooks/useSectionReached.test.ts`
- `web_app/src/hooks/useSectionReached.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/DataStories.tsx`
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- …and 8 more

## CI Status

See the PR checks on `bbfb09190e9d`.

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

## Agent review (/pr-review), 2026-12-25

Read by the author's own session, so it is not an independent review. Verdict: approve-with-nits, no blocking finding.

Checked:
- Privacy: `meeting_summary`, `decision_headline` and `decision_statement` are in `TEXT_FIELDS`, and the route passes
  the response through `redact_response`, so residents' names are shortened. A test pins the field names.
- No fabricated data: a card with no decision shows none; the Weekly count falls back to the meeting lines' own counts.
- Neutrality: card chips are plain ("split vote", "views on both sides"); the footer and How it works keep the neutral
  line.

Nits:
- `EmbeddedSearchSection.tsx` and its test (from #5336) are now unused; a local safety guard blocked deleting them.
- `AGENTS.md` still says the home numbers card stays; the owner asked on 2026-12-25 to remove the map from Home.
  Changing the rules waits for the owner.
- `_LEAD_DECISION_SQL` itself has no database test.
