---
pr: 3856
branch: feat/2278-public-comment-links
title: "feat(scrapers): record each government's public-comment links in the survey"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-15
reviewer: cloud worker 3 (self-review against .claude/review-rubric.md)
verdict: approve-with-nits
---

# PR Review: public-comment links in the meeting-source survey (#2278, first slice)

## Summary
Adds a `public_comment` kind to the rule-based link classifier (`page_links`). The meeting-source survey then records each government's public-comment page, request-to-speak form or eComment portal during the visit it already makes. The bronze kind check is rebuilt from `KINDS`, so existing tables take the new value. No model, no extra request, no crawl here. Approve with nits.

## Scope of Change
- `packages/scrapers/src/scrapers/discovery/page_links.py`: `_PUBLIC_COMMENT_TEXT`, `_PUBLIC_COMMENT_PATH`, `_PUBLIC_COMMENT_NOT`, new kind.
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`: `link_kind_check()`; drop and re-add the kind check.
- `packages/scrapers/tests/test_survey_meeting_sources.py`: 7 positive and 3 negative links, the constraint SQL, summary counts.
- `web_docs/docs/development/data-center-meeting-sources.md`.

## CI Status
Checked on the head commit before merge; see the PR's Checks tab. The scrapers tests aren't in the required Backend Tests job; 200 passed locally.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. Only links a government publishes are recorded; none means no row.
- Personal data: none. Official pages only, which are linked and never used to contact anyone (AGENTS.md privacy).
- Destructive changes: `DROP CONSTRAINT IF EXISTS` / `ADD CONSTRAINT` on a CHECK; no rows are touched. The added check is a superset of the old one, so existing rows pass.
- Scraping rules: unchanged. Same pages, same fetcher, same politeness.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `public_comment` now wins over the older kinds, so a link such as "Addressing the City Council" is no longer filed as `officials`. That is the intent, but the first real run should be spot-checked for misfiled links.
- The re-added constraint takes a brief lock on the bronze table during `--apply`. The table is small, so this is fine.
