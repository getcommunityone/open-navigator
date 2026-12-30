---
pr: 5653
issue: 5529
branch: fix/5529-policy-question-address-filter
title: "fix(privacy): policy question rows no longer show an address the headline hides"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code (self-review)
head_sha: 8c168ef3ce271e25f486e4c2a14fdbbc4d4ae7e1
verdict: approve-with-nits
---

# PR Review: policy question rows no longer show an address the headline hides

## Summary

A decision's street address is no longer served beside a headline whose own address the privacy filter hides. One helper,
`address_may_show`, decides for the policy question rows and for the Topic map of Reels.

## Checked

- The new cases failed before the fix and pass now; no existing test was changed.
- Whole suite: 13,602 passed, 117 skipped.
- No other route or export serves `decision_place_label`. The Neon sync only copies the table.
- No response field changes name or type. The regex work runs in a thread, off the event loop.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in the code. How many real rows lose their address was not measured: this session can't reach the warehouse.

### 🔵 Nit (Minor)

- The helper takes an optional `statement` that the issue's contract doesn't list. It applies the rule of #5543.
- A business address in town that the headline already prints can now be listed on the Topic map. Before, the filter's
  wording check could drop it.
- The headline's address and the field are matched on number, street and the first letter of the street's type, so
  "12 Test Drive" and "12 Test Drove" would count as the same.
