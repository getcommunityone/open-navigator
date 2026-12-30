---
pr: 5648
branch: feat/5596-meetings-page
title: "feat(meetings): a Meetings page with what is coming up and what past meetings decided"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: ee795ca4110384ac168e6c4dd7a9f4ca3e5452c0
verdict: approve-with-nits
---

# PR 5648 review

## Summary
`/meetings` lists the meetings coming up in the reader's state, and past meetings with what they decided. It replaces a "Page not found".

![The Meetings page on a phone and a computer](https://github.com/getcommunityone/open-navigator/blob/ee795ca4110384ac168e6c4dd7a9f4ca3e5452c0/pull_requests/assets/5648/meetings.png?raw=true)

## Scope of Change
- API: `GET /api/meetings/upcoming` (new list), three filters on `GET /api/meetings`, and Home's sample moved to `/api/meetings/next`. Types regenerated.
- Web: `MeetingsPage` with `ComingUp` and `PastMeetings`, the footer link, the sitemap entry and the header's place rule.
- Docs: `meetings-page.md`, the site map and Home's design page. No table or model changes.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.

## Findings
### 🔴 Blocking
None.

### 🟡 Important
None.

### 🔵 Nits
- `/api/meetings/upcoming` now answers with a different shape than it did for one day. Only Home used the old one, and it is moved
  in this change. A browser tab left open from before shows no sample until it is reloaded.
- The total for Coming up counts every calendar entry, as the town page does, and the list leaves out the few that aren't
  meetings, so it can end a little before the total. The docs say so.
- The theme rules are written twice, because the API is deployed without the `llm` package. A test compares the two.
- All states, newest first, takes 0.6 seconds locally; one state takes under 0.1.

## Neutrality and privacy
- Every result has the same color. The words are "Split vote" and the recorded count, never "contested" or "clash".
- Headlines are marked as written by AI. Titles and headlines go through the same name and address step as every meeting list.
- Unsafe titles are dropped by `is_unsafe` before they are served, with a test.
- A coming meeting's title is plain words, and its links say what they open. Every past meeting opens our own page.

## Verification
- `pytest`: 195 passed. `vitest`: 115 passed, 0 failed. `npx tsc --noEmit`: exit 0.
- A browser at 390 and 1440 wide on real Alabama data: no page errors, no sideways scroll, and the first coming meeting is on the first screen.
