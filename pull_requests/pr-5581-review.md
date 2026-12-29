---
pr: 5581
branch: fix/5579-story-test-leaflet
title: "test(web_app): keep the topic story test from loading leaflet"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 22799ee66c3c655f89e08673d2fed0027b6f95e3
verdict: approve
---

# PR Review: test(web_app): keep the topic story test from loading leaflet

## Summary

A stand-in for the lazily loaded conferences panel, so the test file can't fail the run after its tests have passed.

## Scope of Change

One test file, one stand-in and its comment. No page, API or data change.

## CI Status

The checks run on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- No test in this file reads the conferences panel, so nothing is covered less than before.

## Verification

- A probe that recorded each lazy map part as it loaded found this one only.
- The file's 25 tests pass.
