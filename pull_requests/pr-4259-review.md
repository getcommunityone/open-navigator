---
pr: 4259
branch: fix/4258-address-not-kept
title: "fix(privacy): drop a typed address once it has found the place"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator (Claude Opus 5.5)
head_sha: c1452679782640c0f05d50ad0ee8519900c704d7
verdict: approve-with-nits
---

# PR Review: fix(privacy): drop a typed address once it has found the place

## Summary

The place picker said nothing was stored, but a typed street address and its coordinates were saved in the browser,
printed in the console, and written to the access log and to request traces. This change keeps only the place (state,
county, city, kind of place, school board), removes what an earlier visit saved, and masks the geocoder's query in the
log and in spans.

## What was checked

- **Every save goes through `savedPlace`.** `setLocation` is the only writer, and the value an earlier visit left is
  cleaned when it is loaded, then saved again without the address.
- **Nothing reads the dropped fields.** No code reads `location.latitude`, `.longitude` or `.address` from the saved
  place (searched `web_app/src`).
- **Masking is limited to the geocoder.** `q=` is masked only under `/geocode/`; an ordinary search keeps its `q`
  (tested in both the log and the span).
- **Secrets, fabricated data, destructive changes:** none.
- **Tests:** 99 Python tests (core-lib redaction, unsubscribe and telemetry) and 27 web tests passed locally; type check
  and ruff clean.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The third `savedPlace` test reads source files as text. It guards the wiring but would break on a harmless rename.

## Verdict

**approve-with-nits**
