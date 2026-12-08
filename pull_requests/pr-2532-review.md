---
pr: 2532
branch: fix/2531-community-resources-newlines
title: "fix(web_docs): community resources page renders past Section 8; link Crisis Text Line and 988 (#2531)"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: claude (coordinator review, replaces the heuristic bot file)
head_sha: 98d952081
verdict: approve
---

# PR Review: #2532

## Scans
Secrets, fabricated data, personal data, destructive changes: none. Docs only.

## Verified
- Only lines 150–151 had literal \n converted, so code blocks elsewhere are untouched. The page goes from 151 to 529 lines, and the admonition closes.
- The crisis numbers are unchanged and correct: 988 call or text, Crisis Text Line text HOME to 741741, SAMHSA 1-800-662-4357. The links go to the services' official sites.
- The Docusaurus build is green in CI.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
None.

## Verdict
**approve**
