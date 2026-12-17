---
pr: 4279
branch: feat/4278-home-weekly-signup
title: "feat(web_app): offer Our Town Weekly on home for a known town"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: Our Town Weekly on home

## Summary

Home's town block now ends with the weekly email's sign-up, for a town that has an edition. It reuses `NewsletterSignup`
as the town page does, so the double opt-in, the signed-in follow and the events are the same code.

## What was checked

- **Who sees it.** A town with an edition does. `/`, a whole state and National don't, at 320, 390 and 1280 px. A town
  with no edition, or no page, doesn't (tests).
- **Simple first (AGENTS.md).** One heading, one line, one field, one button. The button is outlined, because "Open
  [town]'s page" leads this block.
- **No promise we can't keep.** "Every Monday" is the existing schedule, as the town page says. Where the server can't
  send email, the form isn't shown and the follow button takes its place.
- **Privacy.** Nothing new is stored. The browser check faked the server's answer, so no email was sent.
- **Type check and tests pass.**

## Findings

### Blocking

None.

### Nits

- The home numbers card rules don't apply here: the card and its rows are unchanged.
