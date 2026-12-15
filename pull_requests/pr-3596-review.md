---
pr: 3596
branch: feat/3594-release-process
title: "feat(release): release process, one product version from the git tag, and a release command for v1.0.0"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (Claude Code), after the github-actions auto-review
verdict: approve-with-nits
---

# PR Review: feat(release): release process, one product version from the git tag, and a release command for v1.0.0

## Summary
This PR adds the release process the owner asked for on 2026-12-14. The decision page is `web_docs/docs/development/release-process.md`. The git tag is the single product version: the API reports it on the new `GET /api/version`, on `/health` and `/api/health`, and in the OpenAPI version. The footer links a real release tag to its GitHub Release. `python -m hosting.release` tags, writes notes, cuts patches and publishes, and each of those is a dry run unless you pass `--apply`. `deploy-huggingface.sh --ref <tag>` deploys a tag, which also gives a rollback, and every deploy bakes the version into the Space build. CI now runs on `release/**`. It creates no tag and no GitHub Release, and it doesn't touch `AGENTS.md` or `CLAUDE.md`. The tests cover each new behaviour. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 20 (+1057 / -46, excluding `web_app/src/lib/api.types.ts` and this file)
- Areas touched: api / web_app / web_docs / packages (hosting) / ci / Dockerfile.huggingface
- Commits: eeded8a32 feat(release): release process, one product version from the git tag, and a release command for v1.0.0; the review-file and follow-up commits
- Range reviewed: `d25b28646..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read before merge |
| Documentation Build | read before merge |
| Backend Tests | read before merge |
| API Types | read before merge |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The deploy script reads no new secret, and the release command calls `gh` and `git` with no token handling of its own.
- Fabricated data: clean. The hard-coded `1.0.0` and `2.0.0` are removed. An unbaked build reports `"dev"` and a `null` commit. The footer shows nothing unless the value is a real `vX.Y.Z[-rc.N]` tag. The notes print "Data: not recorded" when `data_version` can't be read.
- Personal data: clean. `/api/version` returns only the version, the commit sha (this repo is public) and the data hash.
- Destructive data changes: none. `patch --apply` can create a `release/vX.Y` branch on origin, and it never deletes one.

## Strengths
- The git tag is the one source of truth, with no VERSION file to drift and no bump commits.
- Every command that writes is a dry run by default. `tag` checks that the four required checks are green on HEAD, which follows the CLAUDE.md merge rules.
- The version is written into the copied Space Dockerfile after the copy. The old cache-bust seds edit the root `Dockerfile` before `cp Dockerfile.huggingface Dockerfile` overwrites it; this PR doesn't repeat that ordering mistake.
- `run_deployment --ref` only accepts a release tag, so arbitrary text never reaches the shell script's arguments.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None outstanding. Fixed in this branch during review: `publish` read the tag locally without fetching tags first. A tag pushed from another machine would have made `git log` fail. `publish` now runs `git fetch origin --tags` first.

### 🔵 Nits / suggestions (Minor)
- `packages/hosting/scripts/huggingface/deploy-huggingface.sh`: the existing cache-bust `sed` lines still edit the root `Dockerfile`, which `cp Dockerfile.huggingface Dockerfile` then overwrites, so the Space's `CACHE_BUST` values never change. This is pre-existing and outside this PR's scope. The new `APP_VERSION` / `APP_COMMIT` lines do change on every deploy, so the frontend layer rebuilds anyway.
- `run_deployment.py` keeps its `Optional` / `List` annotation style (ruff UP006/UP045) to match the rest of the file.
- `Dockerfile.app` (the Azure image) doesn't bake `APP_VERSION` yet, so that image reports `dev` until its build passes the value.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #3594 has all four parts; branch `feat/3594-release-process`; `Closes #3594`; Jira SCRUM-2370 (triage until the launch story exists) |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | See scans |
| New Python in `packages/` | Yes | `hosting.release` is a `python -m` CLI; nothing in `scripts/` |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label / match evidence | n/a | |
| Docs | Yes | New page is kebab-case with frontmatter; release-history, huggingface-spaces and quick-reference updated |
| Telemetry and logging | Yes | The CLI logs with loguru; the new route runs under the app's existing instrumentation |
| Tests | Yes | API endpoint and helpers, footer link, notes grouping, version ordering, tag guards, patch guard, deploy `--ref` wiring, Dockerfile ARGs |
| Shared libraries | Yes | `packages/hosting` tests (98) and their dependents `tests/test_load_tab_*` and `test_load_assign_questions_885.py` (54) passed |

## Test Coverage
Run locally:
- `pytest tests/test_api_version_3594.py tests/test_api_app_meeting_routes.py tests/test_data_version_3532.py tests/test_data_version_3538.py tests/test_api_response_cache_2383.py tests/test_response_cache_allowlist_3540.py`
- `pytest packages/hosting/tests` and its dependents
- `ruff check` on the new Python files
- `web_app`: `npx tsc --noEmit`, and vitest on `releaseVersion.test.ts` and `footerLinks.test.ts`
- `npm run gen:api`
- `bash -n` on the deploy script

Not exercised: a real `tag --apply`, `patch --apply`, `publish --apply` or an HF deploy. Each of those waits for the owner's release-day go.

## Verdict
approve-with-nits. Nothing blocks the merge. The nits are recorded here and are not filed as issues.
