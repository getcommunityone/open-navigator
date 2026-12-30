---
pr: 5694
branch: fix/5693-news-item-join
title: "fix(news): build the news table in seconds, not minutes"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: beafdf0867dae5ca47d6b1fbfbd10f099f747359
verdict: approve
---

# PR Review: build the news table in seconds, not minutes

## Summary

`news_item` joined its picked rows to the grouped links by url. Postgres expected a few hundred of each, chose a nested loop, and
compared about 9 billion pairs. The grouping now carries the picked row's id, and the join is by that id.

## Scope of Change

One join in `dbt_project/models/marts/news_item.sql` and one test.

## CI Status

Opened on 2026-12-30. Merge only when every required check is green on the newest commit.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

None. `news_item_id` is the key of `bronze.bronze_news_item`, so the join can't double a row; no id appears twice today.

## Neutrality and privacy

No text, name or served field changes.

## Verification

- The new query and the table the old one built were compared on the local warehouse, read only: 99,591 rows each, and no row
  that is in one and not the other. 2.8 seconds against 464.
- 24 tests pass in the two news test files, one of them new.
