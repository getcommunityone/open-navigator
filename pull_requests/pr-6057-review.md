---
pr: 6057
branch: perf/6054-my-block-first
title: "perf(web_app,api): My block opens first when signed in, and doesn't wait for the officials list (#6054)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code
head_sha: 6668f256a
verdict: approve
---

# PR Review: perf(web_app,api): My block opens first when signed in, and doesn't wait for the officials list (#6054)

## Summary

Home's plain address opens a signed-in reader with a saved neighborhood on My block. The tab draws what is around the block
without waiting for the decisions, and the officials' name list is built faster. Reviewed by the agent that wrote it.

## Scope of Change

- `api/routes/near_home.py`, `packages/core-lib/src/core_lib/privacy/names.py`, `packages/core-lib/src/core_lib/privacy/served.py`
- `web_app/src/pages/HomeV9.tsx`, `web_app/src/components/feed/`, `web_app/src/utils/feed.ts`, `web_app/src/lib/myNeighborhood.ts`
- Tests for each, and `web_docs/docs/development/home-decisions-first.md`

## CI Status

See the PR checks on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean
- Personal data: the name rules are unchanged. Old and new code were compared on all 69,557 names and 11,760 places: no
  difference. The list is still in hand before any headline is shown, and a test holds that order.
- The address still never says where a reader lives: `/?scope=towns` names only the list.

## Strengths

- Measured before and after, and the cause was found before it was changed.
- A reader with no neighborhood saved isn't opened on an empty tab.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- A signed-in reader with no neighborhood saved sees the My block skeleton for a moment before their towns.

## Verdict

**approve**
