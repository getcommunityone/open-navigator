---
pr: 2703
branch: fix/2555-off-vpn-connection-retry
title: "fix(scrapers): state directory crawl tries the home line when the VPN drops the connection or gets a bot check"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 7c7850aaf2963efb52de9493ddf05f35d77216c9
verdict: approve
---

# PR Review: fix(scrapers): state directory crawl tries the home line when the VPN drops the connection or gets a bot check

## Summary

Automated review (#648) for PR #2703 on `fix/2555-off-vpn-connection-retry`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/state_directories/crawl.py`
- `packages/scrapers/tests/test_state_directories_off_vpn.py`
- `web_docs/docs/data-sources/usagov-state-local-directories.md`

## CI Status

See the PR checks on `7c7850aaf296`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
