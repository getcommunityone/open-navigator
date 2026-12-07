---
pr: 2389
branch: fix/2387-openpublica-nan-json
title: "fix(openpublica): store NaN values in transcript responses as JSON null"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-opus-5-5
head_sha: 541ad82fd2ca53d30cce637b385a8fbf2eaf6ae5
verdict: approve
---

# PR Review: store NaN values in transcript responses as JSON null

## Summary

`_clean` maps non-finite floats to None, so a transcript response with `NaN` stores as JSON `null` instead of
stopping the loader. All other values are untouched, in line with keeping the source whole in bronze.

## Scans

- Secrets, fabricated data, personal data, destructive changes: none.

## Checks

- 27 tests pass (new: NaN/Infinity become null, finite numbers kept); ruff clean.
- Live: transcript `698e6577ee063b974335e80a`, which stopped the download, is now stored.

No findings.
