---
pr: 5066
branch: fix/2577-town-website-coverage
title: "fix(dbt): CT consolidated town websites and no CDP URLs (#2577)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: coordinator
verdict: approve
---

# PR Review: fix(dbt): CT consolidated town websites and no CDP URLs (#2577)

## Summary

Serves Connecticut consolidated city-towns the same-named city's website, and clears `website_url` on statistical
(`funcstat` S) places. Docs and singular tests cover Bridgeport inherit and CDP non-serving. Maine's sub-90% gap stays
on #2577 (`Refs`).

## Scans

| Scan | Result |
|---|---|
| Secrets | Pass |
| Fabricated data | Pass — coverage counts from dated warehouse check |
| Personal data | Pass |
| Nonprofit / neutral | Pass |
| Destructive / bulky data | Pass — mart logic only; no DROP |

## Findings

None blocking.

## Verification

- `dbt run --select jurisdictions` via `hosting.dbt_guard` — PASS
- Three singular tests — PASS
- CT 169/169; CDP served URLs 0

## Verdict

`approve`
