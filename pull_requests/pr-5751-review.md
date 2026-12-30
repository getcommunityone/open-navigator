---
pr: 5751
issue: 5749
branch: feat/5749-reels-word-captions
title: "feat(reels): large captions that light up each word as it is spoken (#5749)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: fa7d47ccf90331e9db79038ec0ef6f50ab7e782e
verdict: approve-with-nits
---

## Summary
Large captions under the playing clip, a few words at a time, with the word being said lit.

## Scope of Change
`ClipCaptions.tsx` (new), `captionPhrases` and `phraseAt` in `clipWords.ts`, the player's clock in `useClipPlayer.ts`, one element in `ReelStage.tsx`, and the design page.

## CI Status
Must be green on the newest commit before merging.

## Findings
- 🔴 Blocking: none.
- 🟡 Should know: the look and the timing were checked with a stand-in player, because the automated browser doesn't play YouTube's video. `unloadModule('captions')`, which hides YouTube's own captions, isn't in its published API: if it does nothing, both captions show.
- 🔵 Nits: with #5744's file player there is no clock yet, so those clips will show no captions until it passes one on.

## Neutrality and privacy
The words are the recording's own. They pass `heldBack`, the filter Details uses, with the half minute before the clip read too. Tests cover a name, an address and a child. The pictures name one councilman, an official.

## Verification
239 Reels tests and the type check pass. Watched the lit word move through 24 steps, freeze on pause, and turn off.
