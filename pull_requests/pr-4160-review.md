---
pr: 4160
branch: docs/4159-data-size-storage
title: "docs(storage): how big our data is and where each kind should live"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (Claude Code), self-review
verdict: approve-with-nits
---

# PR Review: data size and storage page

## Summary

Docs only. Adds `data-size-and-storage.md` and a link from Backups. Closes #4159.

## Scans

- Secrets, personal data, fabricated data, destructive changes: clean. No account names, addresses or connection strings.

## Checks

- Recomputed every derived figure from the measured ones: per-meeting sizes, yearly growth, monthly storage costs and
  the 2025-2026 search subset (116,524 meetings at 62 KB is 7.2 GB).
- Azure prices match the public price list read on 2026-12-16. The Lakebase price is dated 2026-12-07 and says so.
- #2512 tested a view for `events_text_search` and found it too slow; the page says so.

## Findings

### 🔴 Blocking

None.

### 🔵 Nits

- Audio per meeting (21 MB) rests on 18 videos. Measure again once the large audio download lands.
- Lakebase's price and the live database's size were not read live.
