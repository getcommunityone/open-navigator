---
pr: 4544
branch: feat/4222-school-geocodes
title: "feat(schools): a point for every public school from the NCES EDGE geocodes (#4222)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: d067a2d3ae05191e382a1adc8fbb04b733ba7f1e
verdict: approve
---

# PR Review: school coordinates (#4222, first part)

## Summary

A package loader for the NCES EDGE public school geocodes and two coordinate columns on `public_school`.

## Checks

- 102,178 schools loaded, all with a point; every open school in the mart has one. Build and contract tests pass.

## Rules

- New code in `packages/` as a `python -m` module; typing in dbt. Public-domain federal file, fetched once as
  open-navigator, cached. No student data. ODCS regenerated for the served mart; docs in the same PR.

## Nits

- None.
