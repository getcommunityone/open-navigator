---
pr: 6108
branch: feat/6107-block-by-address
title: "feat(near-home): choose your block by address or nearest intersection, named by its streets (#6107)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: claude-code
head_sha: e839c8acee14d41232bfb74a11a25ee0a95ad365
verdict: approve-with-nits
---

# PR Review: feat(near-home): choose your block by address or nearest intersection, named by its streets (#6107)

## Summary

`/near-home` first asks for an address or the nearest intersection. `POST /api/near-home/find` gives the address's Census block, or the
blocks that meet at the corner, each named by its streets. The owner asked for it on 2027-01-02, which changes #4340 for this page.

## 🔴 Blocking

None.

## Checked

- **Privacy.** The text is sent in a body, on a press of the button only. Tests look for it in logs, spans and errors. The answer holds the Census
  Bureau's point inside the block, never the address's. `POST /api/near-home` still refuses an address. The page says who is asked.
- **No made-up names.** A name needs streets on the block's outline. With none, the block goes by its Census number.
- **Outages.** A stalled Census request is sent again, up to 3 times. An address keeps its block when the map service is down; a corner answers 503.
- **Speed.** Found in review and fixed: naming a block 208 km round took 17 seconds on the main loop. It is now measured at 400 points at
  most, in a thread: 0.65 seconds.
- **Frontend rules.** The picture is in `ChartFrame` with a title and a colour legend, and every block is also a button. No capitals.
- **Run for real** at phone size with a public corner and a public address in Tuscaloosa, plus corners in Chicago and Stockbridge GA.

## 🟡 Nits

- After a tap on the ZIP code's map a block is still called by its tract and block numbers here. PR #6106 changes that map.
- The lookup shares the page's rate limit (20 a minute).
