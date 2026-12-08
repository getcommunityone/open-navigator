---
title: Home hero primary action decision
description: The home page hero keeps one primary action, Start the story; no hard-coded example places; finding your town stays in the header.
---

# Home hero primary action decision

Issue [#1878](https://github.com/getcommunityone/open-navigator/issues/1878), from the outside usability review in #1689.
Decided 2026-12-08 on the owner's instruction to take the recommended option.

## Decision

- **One primary action in the hero: the story's Start button** ("Start the data center story", or the topic's own
  story). It is the only filled button above the fold.
- **Finding your town stays in the header's place control**, on every page, not a second hero action. Choosing a place
  rescopes the hero map, the headline and the Start button together.
- **No one-click example places.** The owner removed hard-coded launch cities in #1179, and this keeps that decision.
  The hero never suggests a town the reader didn't choose.
- **The tax calculator and other tools stay below the hero**, not beside the Start button.

## Why

The review counted five competing actions at the top of the page. The homepage polish rounds toward the owner's 9/10
goal (rounds 23 to 32, #2493 to #2647) have since removed most of them: what's left is one Start button, the topic chips
and the map. The review's "Find your town" first would put a second primary action back, and it already exists in the
header. One action, one question answered (`AGENTS.md`, UX: simple first).
