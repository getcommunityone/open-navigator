---
pr: 5946
issue: 5945
branch: fix/5945-meeting-topics-wrap
title: "fix(web_app): a meeting's topics wrap onto rows instead of scrolling sideways (#5945)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: b1f35f2cd5a7a1d25a90d37bbcf7999154aec95d
verdict: approve-with-nits
---

## What I checked

- Read the whole diff, and a second reader reviewed it. Its four findings are fixed: a cleared topic keeps the keyboard's place, long names fit a 320 px phone, the button hides when there is nothing more to open, and a page test covers 12 topics.
- 35 tests in the two files that cover the card pass, and so does the type check in GitHub's Frontend Build.
- In a browser at 1280, 390 and 320 px, on a meeting with 14 topics: 8 show, nothing is wider than its box, the button opens all 14, no page errors.

## 🔴 Blocking

None.

## 🟡 Should fix

None.

## Nits

- A bar is a little shorter than before, because its percentage now sits beside it. All bars are still the same length, so they compare.

## Privacy and safety

- No new data. The shares are Open Publica's, shown as given, with the link to their page.
