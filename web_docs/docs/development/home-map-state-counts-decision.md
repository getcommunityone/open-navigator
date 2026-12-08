---
title: Home map state counts decision
description: Whether the national story map prints each state's count on the map (no), and where readers find the numbers instead.
---

# Home map state counts decision

Issue [#1737](https://github.com/getcommunityone/open-navigator/issues/1737), from the outside usability reviews in #1689.
Decided 2026-12-08 on the owner's instruction to take the recommended option.

## Decision

**The national map doesn't print a number on each state.** Each state's count stays where it is today:

- the hover card on a desktop (#1691);
- the state's line under the map ("Texas · 71 meetings…") when a state is shown;
- the data table under "How to read this map · data table", which lists every state with its count, on any device.

## Why

- **One thing at a time** (`AGENTS.md`, UX: simple first). The map's job is the picture of where the public took sides.
  Fifty numbers on top of the stance colours make it a table drawn on a map, and the colours stop reading at a glance.
- **Small states can't hold a number.** The north-eastern states are a few boxes wide at the sizes the map is drawn. A
  number would show for big states and vanish for small ones, so the map would look as if small states had none. The
  issue already ruled out estimates for them.
- **A phone gets the numbers without the map.** There's no hover on a phone. The state list and data table under the
  map give every state's real count, the same count the card and the line use.

## What would change this

Only a reader need these routes can't meet, such as a printed or exported map, which would then get its own labelled
version.
