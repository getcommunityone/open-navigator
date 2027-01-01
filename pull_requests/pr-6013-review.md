---
pr: 6013
branch: fix/6010-reels-embed-blocked
title: "fix(reels): clips YouTube won't play on other sites play from archive.org, or leave Reels (#6010)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code (the author's own session)
head_sha: 4628cb911e270ee78f6d8b835072b19054b70ca8
verdict: approve
---

# PR Review: clips YouTube won't play on other sites (#6010)

## Summary

A Reels clip whose YouTube video can't be embedded plays from archive.org's copy of the same recording, or leaves Reels. The
file player asks archive.org for the clip's seconds only.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. YouTube keys go in a request header, never in an address that an error could print; a test checks it.
- Fabricated data: none. Every copy is matched by YouTube video id and length, or by hand with what was compared.
- Personal data: none added. The seed names no speaker. Captions keep the serve-time privacy filter.
- Scraping: archive.org is read through its public search and metadata, one request at a time, as `open-navigator`; any refusal
  stops the run. Nothing is downloaded or stored again.
- Destructive: none. Clips leave `reel`; recordings and transcripts stay.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None left. Found and fixed before this review: a copy of another length played the wrong speaker (length rule, reviewed seed),
and a whole meeting's file took over 30 seconds to start on a slow archive.org server (the cut starts in under 2 on the same one).

### Nits

- The check isn't on a timer: run it by hand, as `check_reel_thumbnails` is. A video blocked in between shows the plain message.

## Checked

- Chrome, through the changed page: the Worcester clip plays at the right words; the blocked message shows with its link.
- archive.org's cut answers partial requests (206), which iPhones need. Not tried on an iPhone.
- Tests for the check, the model's last step (real Postgres), the API field and the player pass; `tsc` is clean.
