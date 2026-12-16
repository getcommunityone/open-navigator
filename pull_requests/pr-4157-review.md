---
pr: 4157
branch: fix/4146-quality-pages-admin-only
title: "feat(admin): data quality and story quality are for admins only"
issue: 4146
reviewed_at: 2026-12-16
head_sha: 5c357c3cbce88e6a689f4e5d4d7a15dda3c9bfd1
verdict: approve-with-nits
---

# Review of PR #4157

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## What I checked
- The admin guard sits on the router, so a route added later is covered too. A test fails if a new route isn't in its list.
- None of the six routes is in the shared response cache. The snapshot answer is also marked `private, no-store`.
- The old file is refused by name before any static folder sees the request, in both API apps. The test proves the file leaks without the guard.
- The Vite dev and preview servers and nginx refuse the same name. A build, the Hugging Face deploy and the Databricks build leave it out.
- The deploy script's change is one exclusion in its existing `git add` line. Everything else in `web_app/public/data` still ships, so the census maps are unaffected.
- The redirects keep the query string, so a saved Story quality link opens on the same story and place.
- The pages stay in this repository under the owner's exception of 2026-12-13 (#3473): they read the `open_navigator` warehouse.

## Scans
- Secrets, fabricated data, personal data, destructive data changes: none found. The change takes data off the public site.

## Worth knowing
- Merging doesn't change production. The file stays downloadable there until the owner deploys, and it is also listed in the Hugging Face Space's public files.
- After that deploy the Data quality page in production says no snapshot is saved, because deploys don't ship the file.

## 🔵 Nits
- The file's name is written in five places (API, Vite, nginx and two deploy scripts). They are in different languages, so each has its own copy. Tests cover each one except the dev server's use of it in `vite.config.ts`, which was checked by hand.
- Some page text still shows table and file names. It is an admin page now, so that is fine for its readers.

## Checks
- 29 tests for this change and the 1,413 web tests in the touched folders passed, the web tests on Node 20. So did the hosting, cache, nginx and export tests (295 in that run). `tsc` is clean.
- On a local server, signed out: 401 on all six routes, 404 on the file.
- In a browser: the three old addresses reach the admin sign-in, and both pages open for an admin (sign-in stubbed in the browser).
