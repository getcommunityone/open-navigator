---
pr: 5656
branch: docs/2858-youtube-quota-granted
title: "docs(web_docs): record the YouTube API quota increase and its conditions (#2858)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: a0b9ba8a6cdb486a3dfa7f8cc3961c96494e4bb7
verdict: approve
---

# PR 5656 review

## Summary
Records the YouTube API quota increase approved on 2026-12-30: the new daily limits, the renewal date and the conditions.

## Scope of Change
- Docs only: `youtube-api-audit.md` (new "Granted" section), one line each in `youtube-continuous-crawl.md` and `youtube-discovery.md`.

## Checks
- The limits match Google's approval email, and the API reports the 2,100 search limit for the project.
- No key, project number, case address or email text is in the diff.
- The renewal date is six months from the approval email, and the page says so.

## Findings
- Blocking: none.
- Follow-up: the Discover ETA still assumes 200 searches a day (#5657).

## CI Status
Read on the PR's Checks tab; merged only with every required check green.
