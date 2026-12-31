---
pr: 5829
issue: 5824
branch: fix/5824-meeting-card-pictures
title: "fix(web_app): meeting cards with no video get a picture, and Disputed decisions widens on its own"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code
head_sha: 2843926cfb826404f0a2551439a55d8ac8c59d47
verdict: approve-with-nits
---

# PR 5829: pictures on cards with no video, and Disputed decisions

## Summary

A meeting card with no video now has a picture of its subject instead of an empty box. "Disputed decisions" said there were
none for Tuscaloosa because the row stopped at the first window; it now widens until it has some, and says which window it is.

## Scope of Change

`StoryLenses.tsx` (the picture and its one note), `homeWindow.ts` and `useMeetingHighlights.ts` (when to widen), their
tests, and two docs pages. No API or data change.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- The side card "How your officials voted" holds newer split votes that this row's list doesn't use. That is how the data is
  built and was so before this change.

## Rules checked

- No made-up data: the cards are real decisions, the window is named on the row, and the pictures are marked as pictures of
  the subject, not of the meeting.
- 32 tests in the changed files pass, the type check is clean, and the row was photographed on computer and phone
  (`pull_requests/assets/5824/`).
- Privacy, neutrality and content safety: no new text or personal data is served.
