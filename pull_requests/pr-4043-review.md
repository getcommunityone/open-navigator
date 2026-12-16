---
pr: 4043
branch: fix/3513-nces-published-file-layout
title: "fix(ingestion): read the NCES district to county file as it is published"
author: claude (local session)
reviewed_at: 2026-12-16
reviewer: the authoring session (no second reader)
verdict: approve
---

# PR Review: fix(ingestion): read the NCES district to county file as it is published

## Summary
Refs #3513. Accepts `STCOUNTY` and converts `LANDAREA` from square miles to square metres. Checked on the real GRF23 file: Tuscaloosa County's districts add up to 1,321 before conversion, which is its size in square miles.

## Scans
Secrets, fabricated data, personal data, destructive changes: clean.

## Findings
None blocking. Nit: every column starting with `LANDAREA` is treated as square miles; a later NCES file in another unit would need a check.

## Tests
`test_nces_school_district_county.py`: 14 pass. The new test failed before the change.
