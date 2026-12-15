---
pr: 3742
branch: feat/3633-storage-target
title: "feat(storage): meeting audio and crawl results go to Azure storage by default"
author: cloud worker 6 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 6), against .claude/review-rubric.md
verdict: approve-with-nits
---
# PR Review: feat(storage): meeting audio and crawl results go to Azure storage by default

## Summary
Adds one storage setting (`STORAGE_TARGET`, default `azure`) behind a small store interface: Azure with Entra ID,
Google Drive through rclone, and local. The audio downloader gets an Azure target that keeps the existing "upload,
check size, then delete the temp copy" guarantee. The old Google Drive path and the old `--target` flag still work.
Tests use fake clients only. No cloud resource is created or changed. Approve with nits.

## Scope of Change
- Files changed: 5 (new hosting module + tests, downloader + tests, docs)
- Areas touched: packages (hosting, scrapers) / web_docs
- Commits: feat(storage): meeting audio and crawl results go to Azure storage by default
- Range reviewed: `origin/main..feat/3633-storage-target`

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types | see PR checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys or connection strings; sign-in is `DefaultAzureCredential`. The account name is not a secret (it is already in `azure-services.md`).
- Destructive: deletes only this run's temp audio copy, after a size match (as before). Never `data/cache`.
- Cloud infrastructure (AGENTS.md): no Terraform, no `az` writes in code paths that run here; only blob uploads when the owner runs the downloader.

## Strengths
- Path segments are sanitized, and `split_path` refuses unknown containers and `..`, so a crafted title can't write outside the two containers.
- The container client is injected, so tests need no Azure.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The default changes to Azure, as the issue asks. A machine without `az login` needs `STORAGE_TARGET=gdrive` until it is signed in. The PR body says so.
- "Crawl outputs upload to crawl-results/…" is delivered as the module and a `put --job` CLI, not wired into a particular crawl job. Which outputs to keep there is an owner choice; the PR body says so.
- `AzureAudioTarget.listing()` lists the whole `meeting-audio` container on each run, which mirrors `rclone lsf -R` today. Fine at current volume.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3633-...`, `Closes #3633` |
| Conventional Commits | ✅ | |
| New Python in `packages/` | ✅ | `hosting.azure.blob_store`, `python -m` CLI |
| Logging | ✅ | loguru |
| Docs | ✅ | azure-services.md |
| Tests | ✅ | all three targets with fakes |
| Shared libraries | ✅ | hosting + scrapers tests: 1,108 passed |
| Cloud infrastructure | ✅ | no apply, no resource change |

## Test Coverage
`pytest packages/hosting/tests packages/scrapers/tests` (1,108 passed). No real upload (no Azure sign-in here).

## Verdict
approve-with-nits: merge when the required checks are green.
