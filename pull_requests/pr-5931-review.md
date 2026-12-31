---
pr: 5931
issue: 5927
branch: fix/5927-agenda-pages-open
title: "fix(api): agendas that are web pages, or that the VPN can't reach, open (#5927)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 81d1a19f65c316f47c0d0b9ef71037f5640c693b
verdict: approve-with-nits
---

## What I checked

- Read the whole diff: `opens_here` in `meeting_official_documents.py`, the proxy loop in `documents.py`, and the tests.
- `pytest tests/test_document_proxy.py tests/test_meeting_official_documents_5714.py`: 66 passed. The test file no longer depends on whether the machine running it has a VPN.
- On a local copy of the branch (port 8044), with real files:
  - `www.roswell-nm.gov` minutes (CivicPlus): 200 and a PDF, in 6.8 s the first time and 0.7 s the second. It failed after 35 s before.
  - `www.northbrookfield.net` agenda (CivicPlus): 200 and a PDF.
  - Two PowerDMS files: 200 in 1.3 s, over the VPN as before.
  - Tuscaloosa County school board: its eBoard agendas come back with `opens_here: false`.
- Every hop still goes through `_validate_public_url`, and the size limit holds on both lines. The proxy still only opens addresses already in our tables.
- A 403 over the home line is final, and 404 and 429 are never asked again. Google and YouTube addresses never use the home line.

## 🔴 Blocking

None.

## 🟡 Should fix

None in this change. Tuscaloosa's 635 SuiteOne files are dead at the source: #5932.

## Nits

- The list of hosts that need the home line is kept in memory, so the first file from each one waits up to 4 seconds again after a restart.
- Only the first address is checked against the hosts that never use the home line, not a redirect's target.

## Privacy and safety

- No new data is stored or shown. Requests still name `open-navigator`.
