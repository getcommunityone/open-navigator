---
pr: 5685
branch: fix/5684-address-no-street-word
title: "fix(privacy): hide a resident's house number when the street has no street word"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 32cc0cc794c59c4727f29116e5daf62dce99de06
verdict: approve-with-nits
---

# Review of #5685

## Summary

The shared text filter now hides a house number after a person's name when the street has no street word, hides the other
numbers on that same named street, and shortens a name right before a hidden address. It closes #5684.

## Scope of Change

- `packages/core-lib/src/core_lib/privacy/names.py`: three patterns, one check for a person's name, one new step after the
  existing address rules, one new step in the name rules. No signature changes.
- 24 tests with made-up names and streets, and two rows in `privacy-and-data-ethics.md`.

## CI Status

Local: 1,610 passed, 2 skipped in the tests that use the filter. The required checks run on the pull request.

## Findings

### 🔴 Blocking

None.

### 🟡 Important

None. The change only hides more; it never shows something that was hidden before.

### 🔵 Nits

- A group whose name starts with a number is hidden after a person's name (5 of the 32 places that changed in 900 real
  summaries). A list of such groups would fix it, if anyone reports one.
- Captions in small letters are still not covered. The pull request says so.

## Neutrality and privacy

The change protects private residents. The tests, the page and this review name no real person and no real address.

## Verification

Ran the old and the new filter over the same 900 Open Publica summaries from the local warehouse and read all 32 changed
places.
