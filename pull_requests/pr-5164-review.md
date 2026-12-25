---
pr: 5164
branch: fix/5162-channel-page-proof
title: "fix(discover): keep a right-name channel when its own page shows whose it is"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 2373cf27771310d0725d27c848661cf13d74684b
verdict: approve-with-nits
---

# PR Review: fix(discover): keep a right-name channel when its own page shows whose it is

Self-review by the agent that wrote the change.

## Summary

Discover refused most right-name channels because a search result doesn't show the state. It now reads the channel's own
page and keeps the channel when the page, or a name no other state has, settles whose it is.

## Scans

No secrets, no fabricated data, no private personal data, no destructive data change. Only public government channel
pages are read.

## Checked

- Scraping rules: `/about`, `/videos` and `/streams` are allowed by YouTube's robots.txt; reads go through the VPN guard, name
  `open-navigator`, run one at a time with a pause, and stop for the run on a 403, a 429 or five unreadable pages in a row.
- A place whose page read was cut short is not stamped as searched.
- Tests: 1,734 passed in `packages/scrapers`; the new ones never reach YouTube. Channels kept in the full dry run were read by hand: four
  that aren't governments ("Tama County Against Turbines") led to checking the whole title, not only its start.
- Loading Concord NC showed that streamed meetings are on the Live tab only; it is now read before a channel is called dead.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

- `recover_refused_channels` uses the private `VidNavigatorSearch._cached` and `_searched_channel_rejection`.
- `youtube_channel_pages.jsonl` only grows; pages older than a week are ignored, not removed.
- "Only state with that name" relies on `public.jurisdictions` being complete.

## Verdict

Approve with nits.
