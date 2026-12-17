---
pr: 4266
branch: feat/4257-plain-names
title: "feat(web_app): use plain names for the site's sections"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: plain names for the site's sections

## Summary

Ten section names change to plain words, read from one list (`web_app/src/utils/plainNames.ts`). Display text only:
addresses, API fields, lens ids and event names are unchanged.

## What was checked

- **Nothing keyed on the old words.** The one lookup by wording, in `HomeMoneyAndSnapshot`, now uses the activity's
  `query`. That component isn't imported anywhere, so no reader saw the wrong figure it could have shown.
- **Accuracy.** The review changed one name: the old "What's New" lists meetings, some not analyzed yet, so it is "Latest
  meetings" and not "Latest decisions". The issue has a dated note.
- **Neutral wording.** "Worth a closer look" and its advisory stay next to "Manual human review recommended". The
  raised-eyebrow face and "make you go hmm" are gone.
- **Tests:** 3,417 web tests, 290 Python tests and the type check pass. A new test fails if an old name returns.
- **Browser:** 11 pages at 320 and 1280 px on a production build, no old name on screen and no sideways scroll.

## Findings

### Blocking

None.

### Nits

- At 320 px the header's "Find your town" is cut short. That was there before.
- Dated change notes in the docs keep the old names on purpose.
