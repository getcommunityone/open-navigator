---
pr: 5576
branch: fix/5575-twenty-town-websites
title: "fix(websites): 20 small towns get their official website"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 7702804ef8384fcd7ff134fe1096c648da5c491b
verdict: approve
---

# PR Review: fix(websites): 20 small towns get their official website

## Summary

Adds 20 rows to the reviewed list of official websites, for places that had none, and a docs rule for harvested `.gov` addresses.

## Scope of Change

One seed file (20 new rows, none changed) and one docs page. No model, API or screen changes.

## CI Status

The checks run on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Chatham, NJ: the township's site is also on record for the borough of the same name, which has its own. That row was there before.
- The rows show only after `dbt seed` and a rebuild of the website tables. This change doesn't run one.

## Neutrality, privacy and giving

- Only government front pages were read, once each, naming `open-navigator`. The two that showed a bot check were left out.

## Verification

- Each of the 20 pages names its place. For the towns that share a name in their state, the page or its address also gives the
  county, ZIP code or kind of government we have on record.
- `tests/test_jurisdiction_website_url_overrides_seed.py`: 2 passed.
