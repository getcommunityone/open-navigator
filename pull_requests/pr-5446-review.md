---
pr: 5446
issue: 5445
branch: fix/5445-brand-kit-old-name
title: "fix(docs): brand-kit.md states the name rule without the old name"
author: jcbowyer
reviewed_at: 2026-12-27
reviewer: claude-code (nightly self-patch)
verdict: approve
---

# PR Review: brand-kit.md states the name rule without the old name

## Summary
Closes #5445. A one-line docs change that clears the `test_old_name_is_gone` failure on `main`: the brand kit now points to `brand-name.md` instead of writing the old name. The guard's exception list doesn't grow.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
None.

## Tests
`pytest tests/test_brand_name.py`: 9 passed.

## Verdict
approve
