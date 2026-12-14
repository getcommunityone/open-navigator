---
pr: 3546
branch: perf/3541-nginx-proxy-cache
title: "perf(hosting): nginx caches page shells, sitemaps and public API answers; crawlers kept off"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: ad5a423b7772e6a968c24bf74a579981882952ec
verdict: approve
---

# PR Review: perf(hosting): nginx caches page shells, sitemaps and public API answers; crawlers kept off

## Summary

Automated review (#648) for PR #3546 on `perf/3541-nginx-proxy-cache`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.huggingface/nginx.conf`
- `api/routes/seo.py`
- `api/seo.py`
- `api/seo_detail.py`
- `tests/test_hf_nginx_cache.py`
- `tests/test_robots_txt.py`
- `tests/test_seo.py`
- `web_app/public/robots.txt`
- `web_docs/docs/deployment/huggingface-spaces.md`

## CI Status

See the PR checks on `ad5a423b7772`.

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
