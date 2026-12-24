---
pr: 5182
branch: fix/5159-home-link-check-search-box
title: "test(web_app): make the header check run to the end at all three widths"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 6e5347ef70c60a3d45335e1482568d0847c0fdca
verdict: approve
---

# PR Review: make the header check run to the end at all three widths

## Summary

Closes #5159. Only a browser check script and one docs line change; no page code. This review was written by the session
that wrote the change.

## Evidence

- Each stale step follows a deliberate page change: the search box's `combobox` role (#4921), no topic row on `/stories`
  (#5143) or home (#5116), and chips that open the topic's page (#5116). `showsTopicRow` and `SiteHeader.test.tsx` state
  the same rules.
- One default run against the local dev server on 2026-12-23: 85 checks ok, none failed, exit code 0 (360, 412, 1440px).

## Checks

- **Weakened tests:** two assertions were removed (a chip swaps the home story, and turns bold), because home has no chips.
  The new ones check that home has no row at every width, and that a chip opens its story with the state and city kept.
- **Secrets, data, privacy:** none touched. The signed-in step still uses a stand-in account at `example.test`.
- **Docs:** `site-navigation.md` names the new `--width` option.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The default run takes about 1 min 45 s; one process per `--width` cuts that to about 1 min 20 s.

## Verdict

**approve**
