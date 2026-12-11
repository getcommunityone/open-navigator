---
pr: 3182
branch: feat/2026-reread-upcoming-agendas
title: "feat(scrapers): re-read upcoming meetings' agendas, so an amended agenda is picked up"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: python-packages-specialist subagent (read-only, Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: feat(scrapers): re-read upcoming meetings' agendas, so an amended agenda is picked up

## Summary
`scrapers.platforms.doctext` now re-reads a document of a meeting dated today or later once its last read is 20 hours old, and stores the server's ETag, Last-Modified and size. Past meetings keep skip-if-done. The review found one important bug: a failed re-read wiped good text. It was fixed on the branch and verified on Postgres with a temporary table. The conditional-GET suggestion is logged as #3183. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 3 (doctext.py, its tests, meeting-documents.md), plus this review
- Areas touched: packages (scrapers), web_docs
- Commits: 756c6dff4 the feature; the failed-re-read fix; a merge of main; the bot review; this review
- Range reviewed: `origin/main...feat/2026-reread-upcoming-agendas`

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types | pending at writing; local: `pytest packages/scrapers/tests` 734 passed, `web_docs` build OK |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean. Personal data: clean (public agenda documents of governments).
- Destructive data changes: none. The table change is `ADD COLUMN IF NOT EXISTS` (nullable). With the fix, a re-read never deletes stored text.

## Strengths
- The re-read is limited to upcoming meetings, so past documents are never fetched again.
- The per-host interval and the stop on 403/429 are unchanged (AGENTS.md Scraping).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- `doctext.py` `_UPSERT_WITH_SOURCE`: a re-read that errored or found no readable text overwrote the stored agenda with NULL. **Fixed**: the upsert keeps the last good read (`_KEEP_OLD`) and moves only `extracted_at`. Verified by running the upsert on a temporary copy of the table (good read, failed re-read, good re-read) and by new tests.
- Politeness: each re-read is a full GET; the stored ETag and Last-Modified aren't sent back. Within the rules, but wasteful. **Logged as #3183.**
### 🔵 Nits / suggestions (Minor)
- `suiteone/doctext.py` and `meetings/doctext.py` still use the 12-column upsert; the new columns stay NULL for their rows. Harmless (nullable, unread).
- Tests match SQL text. A placeholder-count test was added, and the SQL was executed once against Postgres as above.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2026; departures recorded as a dated comment |
| Conventional Commits | Yes | |
| New Python in `packages/` | Yes | |
| Scraping politeness | Yes | unchanged fetcher; follow-up #3183 |
| Docs | Yes | meeting-documents.md |
| Tests | Yes | re-read clause, window, stamp, keep-old, placeholder count |

## Test Coverage
`pytest packages/scrapers/tests`: 734 passed, 2 skipped (before the fix); `test_platforms_doctext.py`: 28 passed after it. `ruff check`: clean on changed files. Upsert executed against Postgres on a temporary table.

## Verdict
approve-with-nits: merge when the required checks are green.
