---
pr: 2382
branch: feat/2307-ai-assistant-action
title: "feat(actions): add to your AI assistant, hidden until the hosted MCP address is live"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: b21d52465eaabe88f00d5afc2c17a0ca0f070df2
verdict: approve
---

# PR Review: feat(actions): add to your AI assistant, hidden until the hosted MCP address is live

## Summary

Automated review (#648) for PR #2382 on `feat/2307-ai-assistant-action`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/actions/AddToAssistant.test.tsx`
- `web_app/src/components/actions/AddToAssistant.tsx`
- `web_app/src/components/stance/NextStepsPanel.tsx`
- `web_app/src/lib/analytics.ts`
- `web_app/src/pages/Developers.tsx`
- `web_app/src/utils/aiAssistant.test.ts`
- `web_app/src/utils/aiAssistant.ts`
- `web_app/src/vite-env.d.ts`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/site-goal-conversion-funnel.md`
- `web_docs/docs/development/take-action.md`
- `web_docs/docs/integrations/mcp-server.md`

## CI Status

See the PR checks on `b21d52465eaa`.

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
