---
pr: 2368
branch: feat/2367-help-actions-install
title: "feat(actions): call and send help listings to someone, and Add to your phone"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: ba7b48121fda5ff195df92e272088dedec72bd8d
verdict: approve
---

# PR Review: feat(actions): call and send help listings to someone, and Add to your phone

## Summary

Automated review (#648) for PR #2368 on `feat/2367-help-actions-install`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-2368-review.md`
- `web_app/index.html`
- `web_app/src/components/actions/AddToPhone.tsx`
- `web_app/src/components/actions/HelpActions.tsx`
- `web_app/src/components/place/GetHelpHere.test.tsx`
- `web_app/src/components/place/GetHelpHere.tsx`
- `web_app/src/components/stance/NextStepsPanel.tsx`
- `web_app/src/lib/installPrompt.test.ts`
- `web_app/src/lib/installPrompt.ts`
- `web_app/src/main.tsx`
- `web_app/src/utils/helpScripts.test.ts`
- `web_app/src/utils/helpScripts.ts`
- `web_app/vite.config.ts`
- `web_docs/docs/development/take-action.md`

## CI Status

See the PR checks on `ba7b48121fda`.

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
