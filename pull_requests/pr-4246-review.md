---
pr: 4246
branch: fix/4244-communityone-navigator
title: "fix(brand): say CommunityOne Navigator in the header, emails and AI assistant"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 76d5ef187e0a34ac3f588dda30edb42f7c3315a1
verdict: approve-with-nits
---

# PR Review: fix(brand): say CommunityOne Navigator in the header, emails and AI assistant

## Summary

Automated review (#648) for PR #4246 on `fix/4244-communityone-navigator`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/__init__.py`
- `api/routes/unsubscribe.py`
- `api/telemetry.py`
- `packages/core-lib/src/core_lib/db/target_url.py`
- `packages/core-lib/src/core_lib/email/message.py`
- `packages/core-lib/src/core_lib/notify/alert_render.py`
- `packages/core-lib/src/core_lib/notify/weekly_render.py`
- `packages/core-lib/tests/test_email.py`
- `packages/core-lib/tests/test_topic_alerts.py`
- `packages/core-lib/tests/test_weekly_email.py`
- `packages/mcp-server/pyproject.toml`
- `packages/mcp-server/server.json`
- `packages/mcp-server/src/navigator_mcp/__init__.py`
- `packages/mcp-server/src/navigator_mcp/actions.py`
- `packages/mcp-server/src/navigator_mcp/api.py`
- `packages/mcp-server/src/navigator_mcp/city_reply_admin.py`
- `packages/mcp-server/src/navigator_mcp/documents.py`
- `packages/mcp-server/src/navigator_mcp/http_app.py`
- `packages/mcp-server/src/navigator_mcp/lookup_admin.py`
- `packages/mcp-server/src/navigator_mcp/meeting_lookup_admin.py`
- `packages/mcp-server/src/navigator_mcp/places.py`
- `packages/mcp-server/src/navigator_mcp/scripts.py`
- `packages/mcp-server/src/navigator_mcp/server.py`
- `packages/mcp-server/src/navigator_mcp/tools.py`
- `packages/mcp-server/tests/test_get_service.py`
- `packages/mcp-server/tests/test_scripts.py`
- `tests/db/test_topic_alerts_db.py`
- `tests/db/test_weekly_email_db.py`
- `tests/test_agents.py`
- `tests/test_unsubscribe_routes.py`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/TopicAlertSwitch.test.tsx`
- `web_app/src/components/settings/EmailPrefsPanel.tsx`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/Unsubscribe.tsx`
- `web_docs/docs/architecture.md`
- `web_docs/docs/case-studies/tuscaloosa-discovery.md`
- `web_docs/docs/citizens/community-events.md`
- `web_docs/docs/citizens/community-resources.md`
- …and 79 more

## CI Status

See the PR checks on `76d5ef187e0a`.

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

**approve-with-nits**
