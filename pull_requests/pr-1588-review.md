---
pr: 1588
branch: fix/1587-homepage-seo-shell
title: "fix(seo): render the homepage through the production SPA route"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: Codex and read-only reviewer
verdict: approve
---

# PR Review: Homepage SEO routing

## Summary

The nginx frontend location now tests for files before delegating to the SPA renderer. A directory match no longer sends the homepage directly to the static index. The existing named location forwards the original path and query and keeps the plain shell available on upstream errors.

## Scope of Change

Two source files for nginx routing and the SEO operations guide. The review covers the complete issue branch against main.

## CI Status

Required checks must be green on the reviewed PR head before merge.

## Scans

Secrets, fabricated served data, private data, and destructive changes are clean.

## Findings

No blocking findings. Frontend directory URLs can now fall through to the SPA. The independent docs, API, hashed assets, service-worker, robots, favicon and sitemap locations keep their matching rules.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first and branch convention | Yes | Closes #1587. |
| Scope and routing | Yes | Original path and query forwarded to the existing renderer. |
| Docs | Yes | SEO operations guide covers the public homepage. |
| Tests | Yes | 25 SEO tests passed. Isolated nginx 1.26 before-and-after checks reproduced the bypass and verified the root, query, story, asset, docs and error-fallback behaviors. |

## Verdict

Approve after required checks pass.
