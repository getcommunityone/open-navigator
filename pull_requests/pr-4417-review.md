---
pr: 4417
branch: test/4392-visitor-journeys
title: "test(web_app): the 16 visitor journeys in a real browser, with a conversion coverage page"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 52ca82dc13475d6eedb793cbdf45e4a706a33a08
verdict: approve-with-nits
---

# PR Review: the 16 visitor journeys in a real browser (#4392)

## Summary

Adds `web_app/e2e/journeys.e2e.ts`, which walks the brief's 16 visitor journeys at 390 and 1280 px, checks widths from
320 to 1440 px and runs axe on the main pages. It fixes what the journeys found: shared story links dropped
`?county=`, the header's home link and the DC and territory pills had names that didn't start with their visible text
(WCAG 2.5.3), and "Get alerts" was too small to tap. Docs: a new `conversion-coverage.md` and the run steps in
`accessibility.md`.

## Checks

- Full run on a production build against the local API: 45 passed, 1 skipped (journey 16 is for phones only).
  Journeys 03 and 04 were then tightened to press the real action and passed again at both widths.
- Unit tests on the changed files: 53 passed. ESLint: no errors (3 older warnings in `TerritoryPills.tsx`).

## Rules

- **Nothing is sent.** Email, text, donation and contact POSTs are answered inside the test. Every request to Google
  Analytics is blocked and the events are read from the page's own queue. The only email address used is
  `journey-test@example.invalid`, which can't be delivered.
- **No invented data.** Journeys read the warehouse's real records. Where this machine lacks a service (email settings,
  the giving switch), the test supplies that one answer and its note says so.
- **Neutrality and privacy.** No new copy on legislation, candidates or religion. The pill names add the state code
  only.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- The journeys need the local API and warehouse, so they don't run in CI. They join `a11y.e2e.ts`, which has the
  same limit, and the coverage page says how to run them.
- A decision card in search results opens by click or Enter but isn't a plain link, so it can't be opened in a new
  tab. The coverage page lists this.

## Verdict

**approve-with-nits**
