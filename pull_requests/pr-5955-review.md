---
pr: 5955
issue: 5954
branch: feat/5954-meeting-reel-export
title: "feat(reels): make a short vertical video of one meeting decision"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 85343b215cfb2a532ba2f6f5fa851cf223f4caea
verdict: approve-with-nits
---

## What I checked

- Two independent readers went through the first version and confirmed six faults. One was blocking: the download skipped the YouTube VPN guard and the shared turn-taking. All six are fixed, and a third reader tried to break each fix and could not.
- Since then: a refused piece ends the download instead of being asked for again, and the docs say residents are labelled by role or as "First L.".
- The closing card, drawn from the committed plan: the neutral line is readable and clear of the app's buttons.
- "6 yes, 0 no" for the Tuscaloosa plan follows from the minutes and the recording, and the card now names both as its source.
- `packages/ingestion/tests/test_reel_export.py` passes.

## 🔴 Blocking

None.

## Nits

- The word lists are a backstop. A person still reads the copy, and watches and listens to the whole clip before posting.
- The real YouTube download was not run with the new safeguards, only faked in tests.
- Any MP4 made before this change lacks the neutral line: render it again before posting.

## Privacy, safety and spending

- The tool publishes nothing and runs only when a person starts it. No paid model. School meetings, minors, home addresses and unsafe words are refused with the Reels page's own rules.
