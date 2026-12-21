---
pr: 5025
branch: feat/5022-resident-money-programs
title: "feat(money): add resident incentives, STR fees, and boat/firearm licenses"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: 15c9bb84fb1bcf2e879351d6c9f5b52c80842981
verdict: approve-with-nits
---

# PR Review: feat(money): add resident incentives, STR fees, and boat/firearm licenses

Read by an independent reviewer, then each finding was checked against the code.

## Findings

### 🔴 Blocking (Critical)

None open. Fixed in this PR:

- `resident_money_program` was missing from `publish_public_serving` and `sync_public_to_neon`, so a fresh publish would have left both page sections empty. Added, with its ODCS contract and API types.
- Two Atlanta rows gave amounts with only a home page as their source, and a third gave a total its official page doesn't state. The first two are removed; the third is corrected and marked closed.

### 🟡 Should fix (Important)

- #5022 stays open: Atlanta's short-term rental fees need a person to open the city's page, which refused our read (403).

### 🔵 Nit (Minor)

- No test covers a local row winning over the state's row for the same `program_key`.

## Verdict

Approve with nits.
