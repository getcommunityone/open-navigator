---
pr: 5565
branch: feat/5564-quiet-header
title: "feat(web_app): a quiet Sign in, a count on Saved, and Donate in the header, as in the mockups"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: c1e0f997fa6bd98416f3bf64ef9b54a082e1c876
verdict: approve-with-nits
---

# PR Review: feat(web_app): a quiet Sign in, a count on Saved, and Donate in the header, as in the mockups

## Summary

The right side of the header follows the owner's three newest mockups: Sign in is plain words, Saved shows its count, and Donate
shows where we may ask for a gift.

## Scope of Change

`SiteHeader.tsx`, `SiteFooter.tsx`, a new hook `useGiveHref.ts`, their tests and one docs page. No route, API or stored value.

## CI Status

Read from the PR's checks on the latest commit before merging.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None open. Found while measuring, and fixed:

- Donate pushed Sign in off the edge of a 390 px phone.
- The search box was 169 px wide at 1360 px. It is 274 px now.

### 🔵 Nit (Minor)

- Donate shows by the reader's own town only. A Georgia reader looking at an Alabama town doesn't see it, which is the safe side.
- On pages with a search box, below 1024 px, Saved and Donate are in the menu only.

## Neutrality, privacy and content safety

- Donate goes to our own form, only in the states on `ASK_STATES`. The mockups show it to everyone; that waits for the owner.
- The saved list stays on the device. The header shows only its length.

## Verification

- `SiteHeader.test.tsx`, `SiteFooter.test.tsx` and `useGiveHref.test.ts` pass.
- Measured at eleven widths from 320 to 1600 px on Home and Search: no overlap, nothing cut off, no sideways scroll.

## Verdict

approve-with-nits
