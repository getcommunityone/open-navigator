---
pr: 5875
branch: fix/5831-talking-about-town-scope
title: "fix(home): what people are talking about counts the reader's own town (#5831)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 883f2ca3809b4e79a367757ddb2e27988938f040
verdict: approve
---

# PR Review: fix(home): what people are talking about counts the reader's own town (#5831)

## Summary

Automated review (#648) for PR #5875 on `fix/5831-talking-about-town-scope`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_center_comments.py`
- `api/routes/data_center_drill.py`
- `api/routes/meeting_quotes.py`
- `api/routes/topic_question_readings.py`
- `api/town_governments.py`
- `pull_requests/assets/5831/desktop.png`
- `pull_requests/assets/5831/phone.png`
- `tests/test_api_town_scope_5831.py`
- `tests/test_api_what_people_say_5567.py`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/api/meetingQuotes.ts`
- `web_app/src/api/questionReadings.ts`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/feed/HomeFeed.test.tsx`
- `web_app/src/components/feed/HomeFeed.tsx`
- `web_app/src/components/home/HomeQuotes.tsx`
- `web_app/src/components/home/HomeTalking.test.tsx`
- `web_app/src/components/home/HomeTalking.tsx`
- `web_app/src/components/say/SayBars.tsx`
- `web_app/src/components/say/SayMeetings.tsx`
- `web_app/src/components/say/SaySides.tsx`
- `web_app/src/components/say/sayWords.test.ts`
- `web_app/src/components/say/sayWords.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/WhatPeopleSay.test.tsx`
- `web_app/src/pages/WhatPeopleSay.town.test.tsx`
- `web_app/src/pages/WhatPeopleSay.tsx`
- `web_app/src/utils/feed.test.ts`
- `web_app/src/utils/feed.ts`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_docs/docs/development/home-decisions-first.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/what-people-say-page.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `883f2ca3809b`.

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
