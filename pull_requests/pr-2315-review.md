---
pr: 2315
branch: docs/2313-privacy-served-not-bronze
title: "docs(rules): personal data blocks a PR only when it is served, not when kept in bronze"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-opus-5-5
head_sha: e5cfa9bc555082d6ca4187010faf72296a770528
verdict: approve
---

# PR Review: personal data blocks a PR only when it is served, not when kept in bronze

## Summary

Wording in `.claude/review-rubric.md`, `AGENTS.md` and the privacy page: private personal data blocks a PR when a
served path (gold/public, the API, the site) exposes it; a source's records kept whole in bronze do not. Matches the
owner's statement of 2026-12-07 on PR #2296.

## Scans

- Secrets, fabricated data, personal data, destructive changes: none (text only).

## Checks

- The users'-data rule and the enrichment, sensitive-trait, minors, scraping and contact rules are unchanged and
  still apply in every layer.
- Changes agent rules: **waits for the owner's "merge"**.

No findings.
