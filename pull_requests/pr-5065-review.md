---
pr: 5065
branch: fix/5064-honest-user-agent
title: "fix(scrapers): send our own name from the county crawler, four other readers and the document proxy"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: 3d7562f987f60057f81e36f315e2f88ea0d6a4d5
verdict: approve-with-nits
---

# PR Review: fix(scrapers): send our own name from the county crawler, four other readers and the document proxy

Read by an independent reviewer, then each finding was checked against the code.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

Both fixed here: the test now also catches `AppleWebKit` and `Chrome/`, and the docs no longer say every reader sends the shared name.

### 🔵 Nit (Minor)

- The CHAMP download was not run under the new name; its host may refuse it.

## Verdict

Approve with nits.
