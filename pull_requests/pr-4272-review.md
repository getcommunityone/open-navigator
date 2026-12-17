---
pr: 4272
branch: feat/4267-search-filters-kept
title: "feat(search): keep every filter, offer a way on when nothing is found, and group result types"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: search keeps every filter

## Summary

The search page's address is now the only place its filters live. Every control changes it through `patchSearch`, so a
filter one control doesn't know about survives a change made by another. Each filter in force shows as a chip that takes
it off, an empty search offers a wider place, and result types sit under plain headings.

## What was checked

- **Two quick taps.** `change` starts from `window.location.search`, not from the last render, so the second tap doesn't
  undo the first.
- **Old links.** `types=contacts`, `leader`, `people` and `person` still work, and so does `jurisdiction_details`.
  `types=none` is new: an address with no `types` already means every type.
- **Scope label rule.** The state and city are the first chips. "Nothing found" names the same place the search used.
- **No invented figures.** Tab counts show only when the API returned one. The Local laws tab no longer stands under the
  last tab's rows and numbers.
- **Tests:** the new helpers and components have tests. No result type is in two groups (a test), and all 14 have one
  (read by hand: a type left out would lose its tab). The type check passes.
- **Browser:** production build at 320, 390, 768 and 1280 px: chips, Back, paging, tabs, quick taps, a copied address,
  nothing found, no sideways scroll.
- **Merged with #4274 (a tab whose count timed out).** Its helpers now decide the tabs on this page. "Nothing found" stays
  away while a count is missing. Found while checking: the headline said "0 results" beside the kept tab, so `totalLabel`
  now says "At least N results" or "Results". Browser, with the API's answers changed to a timeout: the tab stays with
  "—", the page says it took too long, and Try again brings the rows. 1,601 web tests pass after the merge.

## Findings

### Blocking

None.

### Nits

- "Clear all" also takes off the place. The place is one of the chips beside it, so it does what it says.
- A nationwide transcript search is still slow on the local API (#4139, #4162). This change doesn't touch it.
