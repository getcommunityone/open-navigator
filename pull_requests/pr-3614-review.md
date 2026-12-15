---
pr: 3614
branch: docs/3612-readme-sponsors
title: "docs(readme): name VidNavigator as a gold sponsor and link software grants"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (after github-actions heuristic review)
verdict: approve-with-nits
head_sha: b9a0f8b66a6cea866dcdbd4bc79b3f220c2f57a4
---

# PR Review: docs(readme): name VidNavigator as a gold sponsor and link software grants

## Summary

The root README gains a Sponsors section. VidNavigator is named Gold, with a star mark, a link to https://vidnavigator.com and a link to the Python SDK repo. Five software grants the owner already reported as approved are linked in plain words. `web_docs/docs/development/sponsors.md` lists the same organizations, tiers and URLs. The diff adds no amounts, accounts or keys. Verdict is approve-with-nits: the lists agree, and the About page still shows only the Gold sponsor, which this issue left out of scope.

## Scope of Change

- Files changed: 2 (+28 / -1, excluding the auto-review file)
- Areas touched: web_docs (README is the repo root; the governed page is `web_docs/docs/development/sponsors.md`)
- Commits: `9c3995c2b` docs(readme): name VidNavigator as a gold sponsor and link software grants
- Range reviewed: `6e579a4cc..9c3995c2b` (content). `b9a0f8b66` is the heuristic review commit only.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending on `b9a0f8b66` at review time |
| Documentation Build (Docusaurus) | pending on `b9a0f8b66` at review time |
| Backend Tests (Python) | pending on `b9a0f8b66` at review time |
| API Types (OpenAPI -> TypeScript) | pending on `b9a0f8b66` at review time |
| PR conventions (linked issue) | pending on `b9a0f8b66` at review time |
| Detect Docker-relevant changes | pass (not required) |

Markdown only. No package tests, ruff or `tsc` apply. Documentation Build is the check that compiles the sponsors page.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff has public program URLs only. No keys, tokens, cookies or credentialed URLs.
- Fabricated data: clean. No dollar amounts, star counts or invented grant figures. VidNavigator's gives line matches `web_app/src/data/sponsors.ts`. Azure is described as "cloud credit", not the figure stored on #2863.
- Personal data: clean. No addresses, emails or account names.
- Destructive data changes: clean. No cache, parquet or warehouse edits.
- Privacy and data ethics: clean. Public organization names and the program pages already recorded on #2860–#2864. No private person, minor or contact.

## Strengths

- VidNavigator's site and GitHub repo are the public pages already used by the product (`sponsors.ts`) and the org's Python SDK. The star in the README is a mark, not a count.
- Each other link is the Source URL on a `request: granted` tech-grant issue. Esri (#2859, still drafted) is named in the docs page as not listed.
- The README and `sponsors.md` use the same six organizations and the same URLs.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `web_docs/docs/development/sponsors.md` records the software grants as In-kind, and the About page `SPONSORS` array still lists only VidNavigator. The page says so. Putting the same in-kind rows on `/about` would make the site match the README; #3612 did not ask for that, so it stays a follow-up only if the owner wants the About page updated.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `docs/3612-readme-sponsors`. PR body says `Closes #3612`. Issue has Problem, Done when, Contract and Read first. |
| Conventional Commits | Pass | `docs(readme): ...` |
| No fabricated data | Pass | No amounts or counts added. |
| New Python in `packages/` | Pass | No Python. |
| dbt for transformations | Pass | No SQL. |
| Naming | Pass | Not applicable. |
| Keys | Pass | Not applicable. |
| Calendar years | Pass | Not applicable. |
| Scope label matches filter | Pass | Not applicable. |
| Match evidence on filtered tiles | Pass | Not applicable. |
| Docs | Pass | Existing page under `web_docs/docs/development/`, kebab-case, frontmatter kept. No new root markdown. |
| Telemetry and logging | Pass | Not applicable. |
| Tests | Pass | Copy-only change. Documentation Build covers the page. No new served behaviour. |
| Shared libraries | Pass | No package change. |

## Test Coverage

No new behaviour in the API or the app. The content was checked against `sponsors.ts` and the Source rows on #2860, #2861, #2862, #2863 and #2864. Esri (#2859) remains drafted and is not linked as a grantor.

## Verdict

approve-with-nits. Nothing blocking. Merge once the required checks are green on the latest commit and the branch does not conflict with `main`.
