---
pr: 3596
branch: feat/3594-release-process
title: "feat(release): release process, one product version from the git tag, and a release command for v1.0.0"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: eeded8a327b5ea2e9e6940dd34506c5bb96cdbad
verdict: approve
---

# PR Review: feat(release): release process, one product version from the git tag, and a release command for v1.0.0

## Summary

Automated review (#648) for PR #3596 on `feat/3594-release-process`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/ci-build-test.yml`
- `Dockerfile.huggingface`
- `api/app.py`
- `api/main.py`
- `api/routes/version.py`
- `api/version.py`
- `packages/hosting/scripts/huggingface/deploy-huggingface.sh`
- `packages/hosting/src/hosting/deploy/run_deployment.py`
- `packages/hosting/src/hosting/release.py`
- `packages/hosting/tests/test_deploy_release_ref_3594.py`
- `packages/hosting/tests/test_release_3594.py`
- `tests/test_api_version_3594.py`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/releaseVersion.test.ts`
- `web_app/src/components/releaseVersion.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/vite-env.d.ts`
- `web_docs/docs/deployment/huggingface-spaces.md`
- `web_docs/docs/development/release-history.md`
- `web_docs/docs/development/release-process.md`
- `web_docs/docs/quick-reference.md`

## CI Status

See the PR checks on `eeded8a327b5`.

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
