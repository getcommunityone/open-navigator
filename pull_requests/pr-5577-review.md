---
pr: 5577
branch: feat/5567-what-people-say
title: "feat(web_app): a page for what people are talking about, with both sides in their own words"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 757e6d8c75ee568924add116f4ca78a8dbed4200
verdict: approve-with-nits
---

# PR Review: feat(web_app): a page for what people are talking about, with both sides in their own words

## Summary

Automated review (#648) for PR #5577 on `feat/5567-what-people-say`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/data_center_comments.py`
- `api/routes/data_center_drill.py`
- `api/routes/meeting_quotes.py`
- `api/routes/topic_question_readings.py`
- `tests/test_api_data_center_comment_metrics.py`
- `tests/test_api_what_people_say_5567.py`
- `tests/test_privacy_redaction_api.py`
- `web_app/src/App.routes.test.ts`
- `web_app/src/App.tsx`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/api/meetingQuotes.test.ts`
- `web_app/src/api/meetingQuotes.ts`
- `web_app/src/components/ReportMistake.test.tsx`
- `web_app/src/components/ReportMistake.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/footerLinks.ts`
- `web_app/src/components/home/HomeQuotes.test.tsx`
- `web_app/src/components/home/HomeQuotes.tsx`
- `web_app/src/components/say/SayBars.tsx`
- `web_app/src/components/say/SayMeetings.tsx`
- `web_app/src/components/say/SayPicture.tsx`
- `web_app/src/components/say/SayQuotes.tsx`
- `web_app/src/components/say/SaySides.tsx`
- `web_app/src/components/say/sayWords.test.ts`
- `web_app/src/components/say/sayWords.ts`
- `web_app/src/data/seo/routes.json`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/pageClose.ts`
- `web_app/src/pages/WhatPeopleSay.test.tsx`
- `web_app/src/pages/WhatPeopleSay.tsx`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_docs/docs/development/data-center-comment-level.md`
- `web_docs/docs/development/rate-limits.md`
- `web_docs/docs/development/reader-reports.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/development/what-people-say-page.md`
- …and 1 more

## CI Status

See the PR checks on `757e6d8c75ee`.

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
