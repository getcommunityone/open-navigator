---
pr: 3377
branch: fix/1746-ga-contact-golden
title: "fix(scrapers): contact extractor parses a page once and drops non-person rows; GA goldens move into git (#1746)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(scrapers): contact extractor parses a page once and drops non-person rows; GA goldens move into git (#1746)

## Summary
The PR fixes the Georgia contact regression test, which drifted on five counties and stalled on Ben Hill.

- **One parse per page.** The ~30 sub-extractors now share one parse instead of 23 parses of each page. Output is
  byte-identical on 11 restored counties, and Ben Hill drops from 609 s to about 100 s.
- **A final pass drops non-person rows**: labels, file names, meeting titles, and roles swapped with names.
- **The roster fallback stays in its own section.** It no longer reads another section's list as commissioners.
- **The goldens move into git**, with emails hashed.

The reviewer confirmed that no code path changes the shared tree. It found one Important bug, a role swapping with
another role or seat. That is fixed in `73af25898` and covered by unit tests that CI runs. Verdict: approve-with-nits.

## Scope of Change
- Files changed: extractor, GA regression test, new unit test file, 10 generated golden JSON files (44 KB), one docs
  section
- Areas touched: packages (scrapers), tests, web_docs
- Commits:
  - b3a0743ea fix(scrapers): contact extractor parses a page once and drops non-person rows; GA goldens move into git (#1746)
  - 73af25898 fix(scrapers): a role read as a name never swaps with another role or seat; unit tests for the cleaning pass (#1746)
  - (plus a merge from main and the bot's review commit)
- Range reviewed: merge base with `origin/main` to the branch head

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | Read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (no served path).
- Personal data / privacy: clean. The goldens hold names of officials and staff acting in their role, plus emails
  hashed with sha256. No raw address is committed (`grep @` over the goldens finds none). The restored cache stays
  outside the repo, in `~/backups/restore_1746`.
- Destructive data changes: clean. `data/cache` is untouched; the restore went to a separate folder.

## Strengths
- The speed-up was shown to change nothing before any behaviour changed: all 11 counties' bundles are byte-identical
  to `main`'s.
- Every drift is explained row by row in the PR. The ones not fixed here are logged with evidence (#3376), and the
  three tests that fail on `main` too are `xfail(strict=True)`, so they flip to a failure once fixed.
- The golden decision is written down in `official-contacts.md`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed in `73af25898`, kept as a record. In `clean_non_person_contact_rows`, ("Chairman", "Commissioner District 2")
  swapped into person_name "Commissioner District 2". The swap now refuses a title with a digit, a seat word or a role
  word. Covered by `test_a_role_is_not_swapped_with_another_role_or_seat` (4 cases), which fails on `b3a0743ea`.
### 🔵 Nits / suggestions (Minor)
- `_NON_PERSON_NAME_RE` uses bare word boundaries, so an unlikely real name containing "Budget" or "Minutes" as a word
  would lose its name. The reviewer found no such name in the 11 counties.
- Two cleared office rows with the same email both survive the pass; the `dedupe_structured_contact_rows` call right
  after it merges same-email rows.
- The goldens record some of today's junk (sentences as names in Bacon and Bartow, agenda items in Ben Hill). That is
  intended, so any change shows; cleaning them up belongs with #3376.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/1746-…`, `Closes #1746`, the issue has its four parts |
| Conventional Commits | Yes | Co-author trailers |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | Extractor changes in `packages/scrapers`; nothing new in `scripts/` (the bundler fix is deferred to a port, #3376) |
| Docs | Yes | `web_docs/docs/development/official-contacts.md`, "The extractor's regression test" |
| Telemetry and logging | n/a | No new logging |
| Tests | Yes | 22 new unit tests (CI); GA file 13 passed / 3 xfailed with the cache, 17 skipped without |
| Shared libraries | Yes | `packages/scrapers/tests` plus every root test importing the extractor: 785 passed, 12 skipped |

## Test Coverage
- `pytest packages/scrapers/tests` plus the root extractor tests: 785 passed, 12 skipped. The skips need the crawl
  cache or `RUN_LIVE_TESTS`.
- With `GA_CONTACT_CACHE_DIR`, the GA file gives 13 passed, 3 xfailed, 1 skipped (live GROQ) in 118 s. Without the
  cache, all 17 tests skip.
- The live Shelby County roster tests pass (6). Their spoofed user agent is #3375.

## Verdict
approve-with-nits. Nothing has to change before merge.
