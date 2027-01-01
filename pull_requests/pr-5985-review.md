---
pr: 5985
branch: fix/5984-gov-website-overrides
title: "fix(places): 92 governments get their current .gov address"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: data-dbt-specialist subagent (read-only) and coordinator
head_sha: 0cc6dc46a29f440a719c6fd7fbf5e6733392956c
verdict: approve-with-nits
---

# PR Review: fix(places): 92 governments get their current .gov address

## Summary

Adds 92 rows to the `jurisdiction_website_url_overrides` seed and one test. Every id exists, no id or host is repeated, and no
row was found pointing to the wrong government. Places that share a name were checked by county and type.

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean. The rows are governments' public website addresses.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix

- **Fixed:** CodeQL flagged the test for looking for a host inside a longer string. It now compares the host exactly.
- **Resolved:** the saved text of chaplinct.gov, spraguect.gov and holidaylakes-tx.gov was only a title. Opened in a browser on
  2026-12-31, all three are full town sites drawn by a script.

### 🟢 Nits

- 15 addresses weren't confirmed from the page or the federal .gov list, because the site answered 403 or showed a browser
  check. They rest on the .gov name and the 2026-12-25 check.
- warrenar.gov replaces cityofwarren.us. Both showed the same browser check on 2026-12-31.
- The new addresses show only after `int_jurisdiction_websites+` is rebuilt.

## Verdict

**approve-with-nits**
