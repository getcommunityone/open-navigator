---
pr: 3932
branch: fix/3898-audio-upload-blocks
title: "fix(storage): upload meeting audio in 1 MB blocks and default to 24 kbps"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: python-packages-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: fix(storage): upload meeting audio in 1 MB blocks and default to 24 kbps

## Summary
The PR does the three things #3898 asks for. `AzureBlobStore` now builds its service client with 1 MB
`max_block_size` and `max_single_put_size`, so a large file goes up as staged 1 MB blocks. The meeting-audio
downloader now defaults to 24 kbps mono on every scope. The cost table uses the measured sizes.

The reviewer found one Important stale doc (`meeting-audio-source-decision.md` still said data centers keep
64 kbps). It is fixed in a61521f. The verdict is approve-with-nits.

## Scope of Change
- Files changed: 6 (packages/hosting, packages/scrapers, web_docs)
- Areas touched: packages, web_docs
- Commits:
  - ded9719 fix(storage): upload meeting audio in 1 MB blocks and default to 24 kbps
  - a61521f docs(web_docs): meeting audio is 24 kbps on every scope
- Range reviewed: `origin/main...a61521f`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. Entra ID sign-in, unchanged; there are no keys.
- **Fabricated data:** clean. Every size and cost figure comes from the #3898 size test. The reviewer checked the
  arithmetic: 1.963 h gives 21.4 MB and 57.7 MB, and 200,000 meetings × 21 MB is 4.2 TB.
- **Personal data:** clean.
- **Destructive data changes:** clean. Files already stored at 64 kbps are not touched.

## Strengths
- These are the right SDK settings. With a 1 MB `max_single_put_size`, anything larger takes the staged-block path,
  and each 1 MB request gets the default per-request timeout.
- The test really calls `_default_container_client`, with stubbed Azure modules, and checks the kwargs it passes.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed in a61521f.** `web_docs/docs/development/meeting-audio-source-decision.md` still said data centers keep
  64 kbps. It now says 24 kbps on every scope and gives the measured sizes.

### 🔵 Nits / suggestions (Minor)
- **Fixed in a61521f.** There was an extra blank line at the end of `test_download_meeting_audio.py`.
- `hosting/transcript_blobs.py` builds its own `BlobServiceClient` without the block settings. That is fine for
  small JSON.
- `download_audio_to_drive.py` (the old Drive downloader) still defaults to 64 kbps. That tool is out of scope.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/3898-…`; `Closes #3898`; the issue has all four parts |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | Measured figures, with their source |
| New Python in `packages/` | ✅ | |
| Docs | ✅ | `azure-services.md`, `meeting-audio-source-decision.md` |
| Telemetry and logging | ✅ | loguru, unchanged |
| Tests | ✅ | The block-size test and the default-bitrate test |
| Shared libraries | ✅ | The hosting and scrapers tests run |

## Test Coverage
I ran `packages/hosting/tests/test_blob_store_3633.py` and `packages/scrapers/tests/test_download_meeting_audio.py`
locally (Python 3.11): 35 passed. `ruff check` is clean on the changed files. A real upload to Azure can't be tested
here.

## Verdict
**approve-with-nits.** Merge once the required checks are green.
