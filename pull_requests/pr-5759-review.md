---
pr: 5759
issue: 5559
branch: fix/5559-meeting-hides-address-everywhere
title: "fix(privacy): a meeting's page hides an address everywhere once one decision hides it"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code (self-review)
head_sha: b9c332d25ac87eb3a6f515bca384df15bdbf94aa
verdict: approve-with-nits
---

# PR Review: a meeting's page hides an address everywhere once one decision hides it

## Summary

An address one decision hides now goes from the whole answer about that meeting: summary, headline, other decisions,
spending items and Open Publica's copy. It reuses the rule that already compares one decision's fields.

## Checked

- Two of three new tests failed before the fix; all pass now.
- Whole suite: 14,459 passed, 117 skipped. The 155 errors are on `main` here too (Postgres won't start as root); the same
  four files pass as an ordinary user.
- The option is off by default, and a test holds that a list of different records is not compared across records.
- The response keeps its shape, and `decision_statement` is still never served.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in the code. Meetings 82220 and 5771 should be looked at on the real data; this session can't reach it.

### 🔵 Nit (Minor)

- `api/seo_detail.py` still puts a meeting's texts in one object to get the same comparison. It could use the new option.
- An address beside a business in the same text stays (#4420), even when a decision hides it.
