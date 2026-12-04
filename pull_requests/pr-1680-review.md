---
pr: 1680
branch: feat/1672-news-gdelt-bulk-loader
title: "feat(ingestion): land news items from GDELT bulk files into bronze_news_item"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: python-packages-specialist subagent (read-only) and coordinator (Claude Code)
head_sha: d3224fbf
verdict: approve-with-nits
---

# PR Review: feat(ingestion): land news items from GDELT bulk files into bronze_news_item

## Summary

The PR adds the `ingestion.news` package: bronze table definitions and upserts, a link classifier, and a CLI that
reads GDELT's bulk GKG files and keeps US stories that say a curated topic keyword. It replaces the GDELT search
API that answers 429 (#542). A build subagent wrote the first version; the coordinator read it in full, changed the
keep rule on evidence from a real file, and ran the SQL against the warehouse in a rolled-back transaction. A
second, read-only subagent then reviewed `02557087..d15e5051` and found no blocking problem, two important ones and
three minor ones plus test gaps. `d3224fbf` fixes them with tests. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 9 (+1097 / -10), plus this review file
- Areas touched: packages (ingestion), web_docs
- Commits:
  - `02557087` feat(ingestion): land news items from GDELT bulk files into bronze_news_item
  - `d15e5051` docs(web_docs): record the GDELT probe and correct the place rule
  - `2181c7b4` docs(pr-1680): auto-write rubric review [skip review] (replaced by this file)
  - `d3224fbf` fix(ingestion): keep GDELT rows whose title holds a line separator, and read past a bad file
- Range reviewed: `00ec0887..d3224fbf` (the subagent read up to `d15e5051`; the coordinator read the fix commit)

## CI Status

Read on `2181c7b4`. The checks run again on the head commit, and the merge waits for them.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pass |
| Frontend Build (TypeScript + Vite) | pass |
| Backend Tests (Python) | pending when read |
| API Types (OpenAPI -> TypeScript) | pending when read |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The repo's secret and private-key hooks passed on every commit. `--dsn` is read from the command
  line or the environment as the existing loader does; none is in the code.
- Fabricated data in a served path: clean. Nothing under `api/` or `web_app/src/` changes.
- Personal data: clean. The loader never reads the person, quotation, tone or author fields of a GKG row; `raw`
  holds seven named keys. The fixture has those columns blanked and the authors tag removed.
- Privacy and data ethics: clean. One host is read (`data.gdeltproject.org`), through `PoliteFetcher` (robots.txt
  and redirect checks, three seconds between requests). A 403 or 429 raises and stops; nothing retries. The
  User-Agent names `open-navigator` and holds no personal details.
- Destructive or bulky data changes: clean. Tables are created with `IF NOT EXISTS`; nothing is dropped or deleted.
  The fixture is 8 rows.

## Strengths

- Each zip is streamed in memory and only matched rows are landed.
- A file's items, links and log row commit together, so a failed file is read again on the next run.
- The keep rule was changed on measured evidence, and the change is recorded as a dated note on #1672.

## Findings

Line numbers are at `d15e5051`.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`gdelt_gkg.py:231`: `text.splitlines()` also splits on U+2028, U+0085 and four other characters.** A title
   holding one became two short rows, both failed the 27-column check, and the story was dropped silently.
   Verified: a one-row input with U+2028 in the title gave 0 kept. Fixed in `d3224fbf`: rows split on `\n` only,
   with `test_title_with_a_unicode_line_separator_stays_one_row`.
2. **`gdelt_gkg.py:277-281, 345`: one bad zip ended the whole run.** `BadZipFile`, an empty zip or the size guard
   propagated out of `run()`. Fixed: the file is logged, counted as unreadable and skipped, and it is not written
   to the file log, so a later run reads it again (two tests).

### 🔵 Nits / suggestions (Minor)

3. **`store.py:75`: a later row with no title blanked a stored title.** Fixed with `COALESCE`.
4. **`gdelt_gkg.py:389`: `lastupdate.txt` answering 403 or 429 surfaced as "no .gkg.csv.zip entry".** Fixed: the
   same stop check as for a file, then `raise_for_status()`.
5. **`gdelt_gkg.py:188`: the list of two-letter domains US outlets use was short.** Widened (`.ly`, `.to`, `.cc`,
   `.ws`, `.gg`, `.la`, `.am`). It only affects rows that name no place.
6. **Test gaps.** Added: skipping a landed file, the order of upserts, file log and commit, `fetch_file` on 404,
   403 and 429, `--max-files` slicing, a malformed and an empty zip, and `--since` with seconds.

Still open, by design:

- `store.py` imports the private `_dsn` from `community_events` to share one connection rule. A public name is the
  cleaner end state once a second news loader needs it.
- GDELT's page timestamp is read as UTC. The design page lists that as not yet verified.
- No rows are landed by this PR. The first real load runs after merge.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1672-news-gdelt-bulk-loader`; `Closes #1672`; four parts present; the keep-rule change is a dated note on the issue; #1632 and #1669 are linked |
| Conventional Commits | Yes | Every commit; agent commits carry the co-author trailer |
| No fabricated data | Yes | No served path; the fixture is in tests only |
| New Python in `packages/` | Yes | `packages/ingestion/src/ingestion/news/`, run as `python -m ingestion.news.gdelt_gkg`; nothing in `scripts/` |
| dbt for transformations | Yes | The loader only screens rows by keyword at ingestion; all linking is left to dbt |
| Naming | n/a | Bronze tables; `state_code`/`state` apply from the marts on |
| Keys | Yes | Each bronze table has a primary key; the `public` marts come in a later step |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | Both governed pages updated in this PR |
| Telemetry and logging | Yes | `loguru` |
| Tests | Yes | 49 tests for the new package; each review fix has a test that failed before it |
| Shared libraries | Partly | New and neighbouring ingestion tests pass (85). The whole package gives 958 passed and 28 failed locally, all on the NumPy and pyarrow mismatch of #1632, none in a touched file |

## Test Coverage

Tested: the row parser, the keep rule (US place, no place on ordinary and foreign hosts, only foreign places, off
topic, whole words), entity decoding, the `raw` key list, the link classifier and every YouTube URL form, file-name
stepping, status handling, unreadable files, the file-log skip and commit order, and that a dry run makes no
database call.

Not covered by pytest: the SQL itself. The coordinator ran table creation, both upserts twice and the file log
against the local warehouse inside one transaction and rolled it back (14 items, 16 links, no table left behind),
before and after the `COALESCE` change. A pytest for it needs the throwaway Postgres of #1663 wired into this
package.

## Verdict

**approve-with-nits.** Nothing blocks the merge. All six findings are fixed on the branch; the fix commit was read
by the coordinator, not re-read by the subagent.
