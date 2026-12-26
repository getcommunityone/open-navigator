---
pr: 5379
branch: fix/5376-search-topic-help-events
title: "fix(search): start on the page's topic and find public help and events again"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: the author's own session (no second reader)
verdict: approve
---

# PR Review: fix(search): start on the page's topic and find public help and events again

## Summary
Puts back the two parts of #5253 that #5364 took off /search. The API is unchanged. Real data was not checked.

## Scans
- Secrets: clean.
- Fabricated data: clean. The pictures use labelled sample data.
- Personal data: clean. A shelter that keeps its location private shows no address, with a test.
- Nonprofit and neutral: clean.
- Destructive data changes: none.

## Findings
### Blocking
None.
### Should fix
None.
### Nits
None.

## Verdict
**approve**. The owner merges.
