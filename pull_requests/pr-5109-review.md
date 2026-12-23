---
pr: 5109
branch: fix/5106-dbt-no-usage-stats
title: "fix(hosting): dbt runs no longer send usage statistics, which hung them when the network froze"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: df39a5c3d6fae57c13a74e5355c8063f1f7b446b
verdict: approve-with-nits
---

# PR Review: fix(hosting): dbt runs no longer send usage statistics, which hung them when the network froze

Reviewed by the session that wrote it; no second reader.

## Scans

Secrets, fabricated data, personal data, neutrality, destructive data changes: nothing found.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- That dbt hung while posting statistics is inferred from where its log stops, not observed. The setting is harmless if the inference is wrong.
- Only dbt started through `hosting.dbt_guard` gets the setting; a bare `dbt ls` or `dbt parse` still posts.

## Verdict

Approve with nits.
