---
pr: 5082
branch: chore/5081-css-what-semver-alerts
title: "chore(deps): clear the open css-what and semver Dependabot alerts"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: bf9a996baca1549d32a93b6157a7179755666255
verdict: approve-with-nits
---

# PR Review: chore(deps): clear the open css-what and semver Dependabot alerts

Each change was checked against the lockfiles and npm audit. No app code changes.

## Scans

Secrets, fabricated data, personal data, privacy, neutrality, content safety: nothing found (only `package.json` overrides and `package-lock.json`). No data or warehouse change.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- Checked, no change: css-what 8 and parse5 8 are ESM-only (`"type": "module"`, engines `node >=20.19.0`). CI pins `node-version: '20'` (`.github/workflows/ci-build-test.yml`), which installs the latest 20.x. That release loads ESM through `require`, so css-select 5 and cheerio 1.2 can still use them. Locally, `npm ci` in packages/accessibility passed, and cheerio and css-select loaded and parsed with them.
- Checked, no change: semver overrides are scoped (`semver@^7`, `semver@^6`), so no 6.x consumer is moved to 7.x.

### 🔵 Nit (Minor)

- The `web_docs` build wasn't run locally because C: has 11 GB free. The Documentation Build check covers it.
- `apps/rag-chat-app` was updated lockfile-only: its postinstall runs the Databricks `appkit` CLI, which isn't installed here.

## Verdict

approve-with-nits: all three folders report 0 vulnerabilities in `npm audit`, and there's no blocking finding. Merge when the required checks pass.
