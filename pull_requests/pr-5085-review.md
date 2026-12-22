---
pr: 5085
branch: fix/2555-directory-recrawl
title: "fix(dbt): a county's directory link never opens another county's site; record the state re-crawl"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: 9d02d333b13a5e23d119d0da64c32c9766015f8a
verdict: approve-with-nits
---

# PR Review: fix(dbt): a county's directory link never opens another county's site; record the state re-crawl

Reviewed by the session that wrote it; no second reader.

## Scans

Secrets, fabricated data, personal data, neutrality: nothing found. Scraping: one request at a time per host, named as `open-navigator`, stopped at Maryland's 403 and Minnesota's bot check. Data: links were only added to bronze; the model drops one candidate row.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. The rule was compared read-only over every state: 6,523 rows before, 6,522 after. The one row dropped is Greene County, Pennsylvania on `sullivancountypa.gov`; none is added.

### 🔵 Nit (Minor)

- The rule reads "county" in the host, so a Louisiana parish or Alaska borough on another's site isn't caught. No such case was looked for.
- A short county name inside another word in the host ("lee" in "leelanau") counts as its own name, so the link is kept. The rule errs towards keeping.
- The dbt test repeats the model's rule, so it guards against the rule being removed, not against a wrong rule.

## Before merging

The model and its tests are built locally once the topic job releases the dbt lock; the result goes in a comment on the PR.

## Verdict

Approve with nits.
