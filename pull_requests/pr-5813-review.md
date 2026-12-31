---
pr: 5813
issue: 5812
branch: fix/5812-archive-address
title: "fix(ingestion): look web.archive.org up with public DNS, since the VPN's lookup is wrong (#5812)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: Claude Opus 5.6 (author of the change)
head_sha: 419e84a14cc8f2fd6d26a565012fcd9ad1af65d5
verdict: approve-with-nits
---

## Summary

The VPN's name lookup sends web.archive.org to the wrong address. The archive.org readers now ask public DNS, so they work with the VPN on or off.

## Scope of Change

- New `scrapers/net/public_dns.py`, for archive.org hosts only.
- `direct.py` (the home-line retry) and the two readers use it.
- 7 tests, one docs paragraph, and a stale line in the reader's own notes.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- It reaches into httpx's connection pool, as `direct_transport` already does. An httpx upgrade could need both changed.
- Public DNS learns that we looked up archive.org, and nothing else.

## Rules checked

- TLS still checks the certificate against `web.archive.org`, so a wrong address can't pass as the archive.
- Not a way around a refusal: archive.org didn't refuse us. A 403 or 429 still stops the run.
- Other hosts keep the machine's own lookup. 147 government sites were compared, and none had this fault.
- 83 tests pass and `ruff check` is clean.
