---
pr: 5180
branch: perf/5176-shared-site-reads
title: "perf(discover): keep the website reader full across states"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude (separate agent, did not write the code)
verdict: approve-with-nits
---

# PR Review: perf(discover): keep the website reader full across states

## Findings

First pass, request-changes. All three were fixed in 92ea3881e and re-reviewed:

- Each round started its own loader for the channels it found. They now wait in one batch per state (`WebsitePhase`).
- The VPN check could compare an IPv6 address with the IPv4 home address. IPv6 answers are now skipped, and with no answer the guard stops.
- A state's CSV kept only its last round.

Second pass, approve-with-nits. The author fixed these afterwards; the reviewer has not re-read that last commit:

- A stop could take many minutes, one loader per state. No new load starts more than 30 s after a stop.
- One dropped database connection affected every later state. It now reconnects at the next round.

## Nits

- Speed was measured on different places before and after, so it is an indication, not a controlled comparison.
- No test covers a stop in the middle of a round.

## Checked and fine

Every place comes once; one request at a time per host; a 403 or 429 still stops that host; stamps go to the right state.
