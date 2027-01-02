---
pr: 6122
branch: feat/6121-near-home-map-home-miles
title: "feat(near-home): a readable block map with your home on it, distances, and 1, 10 or 25 miles (#6121)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: the author session (Claude Code); no second reader
head_sha: 36817392e0f1fb570683a7f1b8f6f7b254f80bbb
verdict: approve-with-nits
---

# PR Review: feat(near-home): a readable block map with your home on it (#6121)

## Summary

An address on `/near-home` shows its whole Census block on a street map, with a pin on the home. Each place says how far it is, and the
list looks 1, 10 or 25 miles out. A reader can save their home in their own browser. The owner asked for each of these on 2 January 2027.

## Blocking

None found.

## Checked

- **Privacy.** The address's point goes back only to the reader who typed it, with `no-store`. A test looks for the point, the address and
  the block in logs, spans and errors, and finds none. The saved home is written only on a press, and only to the browser. It is read
  by account, so it is off the page after sign-out (seen in a browser with a made-up account). This replaces the 2 January rule that the
  address's point is never returned; `privacy-and-data-ethics.md` says who asked and why.
- **Claims.** "The nearest one on the map is…" shows only when every place on record was sent (tested). Distances say they are straight lines.
- **No colour without a key.** The home, the block, the corner and the pick are in the legend, from the same constants the map uses.
- **Private homes in decisions** still have no distance, at any radius.
- **Speed.** Around downtown Tuscaloosa the list took about one second at 1, 10 and 25 miles.

## Nits

- `FoundPlace.streets` is still sent, but the page no longer draws it.
- A reader sees two save boxes, "Save my home" and "Make this My block". They do different things, but one could do.
- React lint asked about a counter used in an effect's clean-up; it is right as it is, and the line says so.
