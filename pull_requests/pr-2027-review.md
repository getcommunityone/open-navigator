---
pr: 2027
branch: fix/2022-granicus-s3-path-style
title: "fix(scrapers): rewrite underscore-bucket S3 redirects to path-style in platforms.doctext"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(scrapers): rewrite underscore-bucket S3 redirects to path-style in platforms.doctext

## Summary

This PR fixes #2022, where Granicus `AgendaViewer.php` redirects to `https://granicus_production_attachments.s3.amazonaws.com/<client>/<file>` and Python's TLS hostname check rejects the underscore bucket against `*.s3.amazonaws.com`. `PoliteFetcher.get()` now follows redirects hop-by-hop with `httpx.Client(follow_redirects=False)` (preserved through `get_with_direct_fallback`), rewrites virtual-hosted S3 bucket hosts containing an underscore to path-style `https://s3[.<region>].amazonaws.com/<bucket>/<key>`, and leaves all other hosts and the stored `(jurisdiction_id, url_sha256)` key unchanged. Both the should-fix item and minor nits from the initial rubric review were resolved in the follow-up commit. Verdict: **approve**.

## Scope of Change
- Files changed: 3 (excluding this review file)
- Areas touched: packages/scrapers, web_docs
- Range reviewed: `590df3e5..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean.
- **Personal data / privacy & data ethics (#1080):** clean. Targets Granicus public meeting archives (explicitly covered by `AGENTS.md` "Public meeting platforms"), identifies as `open-navigator`, respects 403/429 backoff per hop host, and contains no CareQuest references.
- **Destructive or bulky data changes:** clean. No schema change; `doc.url` and `doc.url_sha256` remain the original Granicus URL.

## Strengths
- Cleanly intercepts redirects across both the primary `httpx.Client` and the `get_with_direct_fallback` retry client via `follow_redirects=False`.
- Rewrites only underscore-containing single-label virtual-hosted S3 buckets (`s3.amazonaws.com` and regional `s3[.-]<region>.amazonaws.com`), leaving `s3-accelerate`, non-underscore buckets, path-style S3 URLs, non-S3 hosts, and spoofed suffixes untouched.
- Checks `stopped_hosts` per redirect hop host so a 403/429 on a shared redirect target stops hitting that target across all subsequent portal redirects.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (resolved in follow-up commit)
- Updated `PoliteFetcher.get()` to check `hop_host = host_of(current)` against `self.stopped_hosts` before every hop and record/log `hop_host` on `403`/`429` responses.

### 🔵 Nits (resolved in follow-up commit)
- Tightened the redirect-loop test to assert `pytest.raises(httpx.TooManyRedirects)` and `len(loop_client.calls) == doctext.MAX_REDIRECTS + 1`.
- Added unit tests covering uppercase scheme/host + explicit port + empty path, 3xx with missing `Location`, and 429 on a shared redirect target.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2022-granicus-s3-path-style`, `Closes #2022`, issue #2022 has all 4 sections |
| Conventional Commits | Pass | Conventional Commit messages with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| Naming | Pass | No schema change, same `(jurisdiction_id, url_sha256)` key and original `url` |
| Docs | Pass | Updated `web_docs/docs/development/meeting-documents.md` |
| Tests | Pass | 62 pytest tests pass + `ruff check` clean |

## Verdict
**`approve`** — Ready to merge once required CI checks finish green and the live Granicus retry counts are posted on #2022.
