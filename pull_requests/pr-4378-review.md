---
pr: 4378
branch: chore/622-drive-under-communityone
title: "chore(drive): keep every Google Drive folder under CommunityOne"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 0f6f0f89bb00d34ab3ab50aed4ad7035dc72a3df
verdict: approve
---

# PR Review: chore(drive): keep every Google Drive folder under CommunityOne

## Summary

Automated review (#648) for PR #4378 on `chore/622-drive-under-communityone`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.gitignore`
- `AGENTS.md`
- `Makefile`
- `packages/core-lib/tests/test_drive_paths_under_communityone_622.py`
- `packages/hosting/src/hosting/backup/runtime_tables.py`
- `packages/llm/src/llm/gpu/colab_io.py`
- `packages/llm/src/llm/gpu/colab_policy_export.py`
- `packages/scrapers/src/scrapers/wikidata/wikidata_fips_gnis_extract_colab.ipynb`
- `packages/scrapers/src/scrapers/youtube/download_audio_colab.ipynb`
- `web_docs/docs/deployment/backups.md`
- `web_docs/docs/deployment/colab-gemma-policy-analysis.md`
- `web_docs/docs/deployment/colab-gpu-diarize.md`
- `web_docs/docs/development/data-requests.md`
- `web_docs/docs/development/release-history.md`
- `web_docs/docs/guides/google-colab-setup.md`
- `web_docs/docs/quickstart.md`

## CI Status

See the PR checks on `0f6f0f89bb00`.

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
