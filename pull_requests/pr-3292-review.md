---
pr: 3292
branch: fix/3101-cluster-grey
title: "fix(map): locations layers draw dark grey, not slate green or teal (#3101)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 63955a0c52816d339d3cadd0d3d75cb2aa9d9c54
verdict: approve
---

# PR Review: fix(map): locations layers draw dark grey, not slate green or teal (#3101)

## Summary

Automated review (#648) for PR #3292 on `fix/3101-cluster-grey`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/SiteBuildingDialog.tsx`
- `web_app/src/components/stance/cameraColor.ts`
- `web_app/src/components/stance/healthColor.ts`
- `web_app/src/components/stance/locationsInk3101.test.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `63955a0c5281`.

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

## Coordinator review

- The owner chose dark grey on 2026-12-11. One constant (SITE_INK) moves the cluster circles, the planned outline and the camera pins. The health pins and the dialog pin now import it instead of hard-coding.
- Stays distinct from the #3108 status colours (test). No reading colour is reused on a locations layer (map colour rule).
- 829/829 home+stance; tsc clean; map-colour-rule.md updated.

Verdict: **approve**. No blocking findings.
