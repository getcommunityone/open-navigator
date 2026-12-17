---
pr: 4277
branch: fix/4273-shared-link-place
title: "fix(web_app): a shared link keeps its own place after a town is picked"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: a shared link keeps its own place

## Summary

`useStickyPlace` (#2426) mistook a freshly opened link for a page from before the reader's pick, because React Router
names the first entry of every page load `default`. `entrySeenAt` counts the first entry of a page load as new when the
browser says the load was a navigation.

## What was checked

- **The bug, before and after, in a browser.** Production builds with and without the change, the same steps, picking
  35401 from the header. Without it, `/search?q=zoning&state=GA` and `/stories?state=GA` open on Tuscaloosa. With it,
  both keep Georgia, on open and on reload.
- **#2426 still holds.** Back to the first page of the visit shows the picked town in both builds.
- **Once per page load.** `firstEntry` is turned off after the first look, so a later Back to that entry isn't taken
  for a new link.
- **Tests:** three new cases; the hook tests and the type check pass.

## Findings

### Blocking

None.

### Nits

- A link opened with the browser's own Back from another site (`back_forward`) keeps the #2426 behaviour. That is the
  same rule as before, and is what the issue asks for.
