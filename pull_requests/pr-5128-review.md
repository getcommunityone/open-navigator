---
pr: 5128
branch: fix/5127-topic-nightly-weekly-lines
title: "fix(dbt): add the weekly edition's lines without running out of temporary space"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 9f6ff2a33
verdict: approve
---

# PR Review: fix(dbt): add the weekly edition's lines without running out of temporary space

## Summary

The topic nightly stopped on 2026-12-23 because `weekly_edition_item` hit the 5 GB temporary-file limit and because
`str_alliance` was compared with links rebuilt without it. The query now joins in an order that stays small, and
`str_alliance` is rebuilt after the links. This review was written by the session that wrote the change.

## Scope of Change

- `dbt_project/models/marts/weekly_edition_item.sql`: incremental branch only; columns, grain and keys unchanged
- `packages/hosting/src/hosting/topic_nightly.py`: one model added to `NIGHTLY_MODELS`
- `packages/hosting/tests/test_topic_nightly_4582.py`: its order is tested
- `web_docs/docs/development/nightly-rebuild-guard.md`

## Evidence (local warehouse, 2026-12-23)

- **Same rows:** the old and new queries match on 34 sampled places (1,664 rows), late lines and counties included.
- **Build:** both tables built together in 134 seconds, no temporary-file error; all their tests passed.
- **Rows added:** 196,036, the total the select gave beforehand. The week of 2026-12-14 went from 0 lines to 20,718.
- **Empty editions:** 1,868 of that week's 4,045 editions have no lines; all are quiet weeks with every count at zero.
  No edition published by this run has meetings or topics and no lines.
- **Tests:** 30 nightly tests pass, and 93 that touch these models passed before the order test was added.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The equivalence check is a sample, not every place: the old query can't finish on all of them.

## Verdict

**approve**
