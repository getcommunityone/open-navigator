---
pr: 5784
issue: 5776
branch: feat/5776-switch-towns
title: "feat(web_app): move between your towns from a town's page (#5776)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: Claude Opus 5.6 (author of the change)
head_sha: c0635df8f3a106e368cf352799529636f1e1e9b3
verdict: approve-with-nits
---

## Summary

A reader with two or more towns gets a row of them at the top of a town's page. Pressing one opens it on the same tab and makes it their active town, as the row on `/your-town` already does.

![The row on a phone, before and after a tap](assets/5776/town-row-phone.png)

## Scope of Change

- `MyTownsRow.tsx`: optional `shown`, the town the page is about, decides the mark. The marked town is scrolled into view, sideways only.
- `TownLayout.tsx`: draws the row over the breadcrumb, also while the town loads.
- Tests for the mark, the same-tab links and no row for one town. Two docs pages.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- A tab the other town doesn't have (Schools, say) opens that tab's own empty message there, as an address typed by hand does.
- The weekly edition page has no row. The guide no longer says it does.

## Rules checked

- No request of its own: the towns come from the saved place and the follows already read.
- Buttons are 44 pixels high, and the marked one says so with `aria-current="page"` as well as a check mark.
- Neutral, plain words. No private data: the picture uses a stand-in account.
- 119 place and town tests pass, `npx tsc --noEmit` is clean, and the switch was tried at both widths.
