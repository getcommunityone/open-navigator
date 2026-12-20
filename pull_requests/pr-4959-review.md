---
pr: 4959
branch: feat/4958-wayback-sites-input
title: "feat(ingestion): add optional sites input to Wayback local news workflow (#4958)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve
---

# PR Review: feat(ingestion): add optional sites input to Wayback local news workflow (#4958)

## Summary

Adds an optional `sites` input (comma-separated `site_key` values) to `workflow_dispatch` on `.github/workflows/ia-local-news-wayback.yml`. When set, only shard 0 runs with `--sites "$SITES"`, allowing quick batches of specific cities without waiting for all 16 shards (~2–3 days). When empty, existing 16-shard behavior is unchanged. Updates `web_docs/docs/data-sources/internet-archive-local-news.md`.

## Scope of Change

- `.github/workflows/ia-local-news-wayback.yml`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none.
- **Destructive data changes:** none.
- **Docs with the change:** `web_docs/docs/data-sources/internet-archive-local-news.md` updated.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

None.
