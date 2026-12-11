---
pr: 3169
issue: 3161
branch: fix/3161-county-quote-card-meeting-link
title: "fix(home): the county quote card on the home topic maps opens our meeting page at the quote"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: the county quote card on the home topic maps opens our meeting page at the quote (#3161)

## Summary

`HomeShapeMap` already passed each county read quote's `meeting_href` (`/meetings/video/<id>?t=<sec>`) to `QuoteCard` as
`analysisUrl`, but `QuoteCard` drew it only when `!compact`, and the `media-meta-quote` slot had no branch for it. Now,
when the caller gives `analysisUrl`, the compact card (phone and the desktop hover) and the slot (beside the video,
before the caller's controls) show "Open the meeting at m:ss →". `readsPassages` gives `null` for a quote with no
`video_id`, so no link is drawn. The full card's "Open the meeting analysis →" is unchanged.

## Scope of Change

5 files (+56 / -7): `QuoteCard.tsx`, `questionReads.ts`, their two test files, and `map-colour-rule.md` (#3077 section).
One commit: `fix(home): the county quote card on the home topic maps opens our meeting page at the quote`.

## CI Status

Not waited for (nightly run). Locally: `npx vitest run` 300 files / 2,376 tests passed; `tsc --noEmit` clean; eslint 0
errors on the changed files (3 fast-refresh warnings that were already there).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. The link and its time come from the served `video_id` / `start_seconds`; the only numbers are
  in test fixtures.
- Personal data: clean. Nothing new about the speaker is shown; the link opens a public meeting record.
- Destructive data changes: none (UI only).

## Rubric

| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch and PR name it | Yes | `Closes #3161`; issue has all four parts |
| Conventional Commits | Yes | |
| Docs with the change | Yes | `map-colour-rule.md` #3077 bullet names the link and when it is absent |
| No fabricated data | Yes | No link without a `video_id` |
| Home numbers card stays / UX simple first | Yes | No card moved or restyled; the link reuses `.qcard-analysis` |
| Contract | Yes | No new API field; route `/meetings/video/:videoId`, parameter `t` |

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. Proven by static-markup render only; not checked in a browser on `/?state=AL`. The desktop hover card (not the slot)
   already holds buttons (play, sound) inside `map-hover-wrap`, which keeps the card open on mouse enter, so the link
   should be reachable, but a quick headless click on a county quote would confirm it.
2. The compact card's prop comment used to say it "holds nothing to click but the recording"; that was already untrue
   (the drill and sound buttons) and the comment is now updated to say the link shows only when the caller gives it.

## Verdict

**approve-with-nits**

## Coordinator review (overnight loop, 2026-12-11 03:5x CST)

Took over after 60+ idle minutes. CI required checks were green on the previous head; bot verdict approve-with-nits, no blocking findings. Merged origin/main and resolved the map-colour-rule.md conflict by keeping both lines: #3161's link sentence and #3176's 'map's own count' wording for the ⓘ. Read the code: a quote with no video_id now gets no link instead of /meetings/video/undefined. Nit: the link is a plain <a href>, so it reloads the page; MeetingLink (#3149) would keep it in the app.

Coordinator verdict: approve-with-nits.
