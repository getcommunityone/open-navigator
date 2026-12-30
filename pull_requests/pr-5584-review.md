---
pr: 5584
branch: feat/5568-search-towns-and-all
title: "feat(search): towns come up as you type, and results open on All"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 71ae52ca9040ae575703b7b2c9a47ad85cbfeabd
verdict: approve-with-nits
---

# PR Review: towns come up as you type, and results open on All

## Summary

Every search box offers towns first, by name or ZIP. Results open on All, with a few of each kind, a count that matches the list it
opens, and Follow buttons that say what they turn on.

![Results for Nashville on a computer](assets/5584/results.png)

![Typing on a phone](assets/5584/typing-phone.png)

![Nothing found, on a phone](assets/5584/nothing-found-phone.png)

## Scope of Change

The places part of the search API (names being typed, ZIPs, everyday names, ties), the site's own topics in the topic results, the
search page, the suggestions list and the empty page; tests and docs. No dbt model or table changes. Old links keep working.

## CI Status

The checks run on the commit that adds this file.

## Findings

A second reviewer, who did not write it, read the branch and used it in a browser. They made four fixes, which are in this pull
request: names found the way people type them, a grant's text cut round the words that matched, everyday names for places, and a
picked kind opening before the others are counted. I read the API changes again: every typed word goes to the database as a
parameter.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- **`/search` still has two search boxes,** the page's own and the header's. It is in the next round of mockup work.

### 🔵 Nit (Minor)

- A few topic and newsletter rows have no marked words, because the privacy filter removed the address that matched. Showing the
  match would show the address.
- A decision whose record names no town says "Town Council, NC".
- An organization count that comes back late is left out, not guessed.

## Neutrality, privacy and giving

- Results go through the same privacy filter as before. A private address is not shown as the reason for a match.
- Topics use the site's own neutral names.

## Verification

- 127 web tests, 63 API tests and the type check pass on the branch with today's `main`.
- 79 counts compared with their own lists over 5 searches: no differences.
- Headless browser at 320, 390, 768 and 1440 px, and by keyboard: no sideways scroll.
