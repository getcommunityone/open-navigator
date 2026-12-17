---
pr: 4148
branch: fix/4144-search-all-states
title: "fix(search): the state filter lists every state and keeps the one you pick"
issue: 4144
reviewed_at: 2026-12-16
head_sha: 557cb58db0a754eb65cdcdce9a82baea124b8337
verdict: approve-with-nits
---

# Review of PR #4148

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, fabricated data, personal data, destructive data changes: none found.

## Worth knowing
- The page now treats "no state in the URL" as All States. Every control on the page that sets a state also writes the URL, so nothing relies on the old behaviour.
- Choosing a state drops the old state's city, county and body. Before, the city stayed and could leave the new state with no results.

## 🔵 Nits
- `handleSearch` still runs on a timer for a few other filters, so they can have the same old-value problem. This PR fixes the state, the state chip and Clear All.

## Checks
- 13 Search tests passed, 6 of them new. The new page test also passed on Node 20, the version CI uses.
- In a browser on the local API: state to state, All States, Back, the chip's × and Clear All. The filter, the URL and the request agreed each time.
