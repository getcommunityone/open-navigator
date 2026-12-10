---
pr: 2977
branch: fix/2976-camera-slate-colour
title: "fix(cameras): camera layer uses the data center maps' slate green, not amber"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 57546b15999c3683a5ea705717a012113472102c
verdict: approve
---

# PR Review: fix(cameras): camera layer uses the data center maps' slate green, not amber

## Summary

Automated review (#648) for PR #2977 on `fix/2976-camera-slate-colour`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/cameraColor.test.ts`
- `web_app/src/components/stance/cameraColor.ts`
- `web_app/src/lib/cameraPopup.ts`
- `web_docs/docs/data-sources/deflock-alpr-cameras.md`

## CI Status

See the PR checks on `57546b15999c`.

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
