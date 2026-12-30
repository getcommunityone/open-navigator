---
pr: 5687
branch: fix/5686-settings-links
title: "fix(web_app): links in Settings open their page"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: eaf7cb743782db3f876566057d010a035f78919e
verdict: approve
---

# Review of #5687

## Summary

The cards in the Settings panel are now links that open in the panel's place. Before, each one also went back a page, so
every card ended on the page the reader came from. It closes #5686.

## Scope of Change

- `Settings.tsx`: `linkCard` draws a `Link` with `replace`; the unused `navigate` is gone.
- `Settings.admin.test.tsx`: four new tests; the old check for `navigate(path)` is gone, because it held the bug in place.

## CI Status

Local: 40 tests passed, type check clean, no eslint errors. The required checks run on the pull request.

## Findings

### 🔴 Blocking

None.

### 🟡 Important

None.

### 🔵 Nits

None.

## Neutrality and privacy

No text, data or permission changes. The admin section is still drawn only for an admin.

## Verification

Replayed the clicks in a browser with a stand-in admin and saved answers. Before the change Data quality and Story quality
ended on `/admin/batch-jobs`; after it each opened its own page.
