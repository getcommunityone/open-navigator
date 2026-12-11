---
pr: 3209
branch: feat/3199-news-paste-admin
title: "feat(admin): news refresh screen saves pasted Google News results into news_story (#3199)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: read-only reviewer subagent (general-purpose, Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: feat(admin): news refresh screen saves pasted Google News results into news_story (#3199)

## Summary
The PR adds `/admin/news-refresh`. A person runs a Google News search from a link the page shows, pastes the results,
checks a preview and saves the stories. Our server never requests Google.

- `ingestion.news.paste` parses the paste. It matches places with code rules against the state's government
  counties, cities and towns in `public.jurisdictions`.
- `ingestion.news.paste_store` writes `bronze.bronze_news_paste*`.
- `stg_news_paste_story` feeds a union into `news_story`. The union adds `source`, `url_kind` and
  `story_at_precision`, and de-duplicates on topic + publisher + normalised headline.

It works end to end on the local warehouse:

- The owner's paste parsed to 10 stories and all 10 were saved.
- `dbt build --select stg_news_paste_story news_story` passed 38 of 38.
- `GET /api/news?topic=data-centers&state=AL` went from 0 to 7.

The review found one important issue and four minor ones; all five are fixed in 173b3c236. The one remaining note is
an existing privacy gate behaviour, now issue #3211. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 35 (+2,409 / -36). This excludes the generated `api.types.ts` and `dbt_project/contracts/*`, the
  paste fixture and this file.
- Areas touched: api / web_app / web_docs / dbt_project / packages.
- Commits:
  - 8271387bb feat(admin): news refresh screen saves pasted Google News results into news_story (#3199)
  - d601f2786 docs(pr-3209): auto-write rubric review [skip review] (CI bot)
  - 173b3c236 fix(admin): review fixes for the news refresh screen (#3199)
  - 238e5a5ca merge of the bot's commit
- Range reviewed: `650b739ff..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass (8271387) |
| Documentation Build | pass (8271387) |
| API Types | pass (8271387) |
| Backend Tests | fail on 8271387: `test_left_out_foreign_keys_are_documented`, because `news_story.paste_story_id` was not listed on the data-contracts page. Fixed in 173b3c236; `test_odcs.py` passes locally (32/32). Re-run pending. |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The pre-commit secret hooks passed, and the diff has no keys, tokens or credentialed URLs. The
  local dev token used for screenshots stayed in the scratchpad.
- **Fabricated data:** clean.
  - Every stored value comes from the pasted page or from code rules over it.
  - A pasted story's link is a search for its exact headline, `url_kind = 'search'`. It is shown as a separate
    "Search for this story" link in the news block, and labelled "opens a search for the headline" on search cards.
    It is never presented as the article.
  - A cut-off story keeps a null date and shows "No date"; no date is made up.
- **Personal data:** clean.
  - `pasted_by` holds the admin's user id, not an email, and the log line carries only the user id and counts.
  - The snippets stay in bronze and staging; `news_story` serves headlines only.
  - Pasted headlines pass `news_gate` and the API's name gate like feed rows.
- **Destructive data changes:** clean. The tables are created with `CREATE ... IF NOT EXISTS` only. Nothing is
  dropped and `data/cache/` is not touched. The fixture is a 3 KB text file.

## Strengths
- The parser keeps to the owner's rule: skipped lines are listed, never guessed. The page shows the cut-off last story
  with a plain note.
- The place rules have specific guards with tests: datelines, team and unit words ("Tuskegee Airmen", "Auburn
  football"), county by full name only, and names two places share.
- The place rules read only `is_government` rows, because Alabama's `town` rows are census divisions while New
  England towns are governments.
- `save` parses the text again on the server and keeps only selected stories found in the paste, so the client can't
  inject rows.
- The on-run-start macro mirrors the API's DDL (the `ensure_data_center_hearing_tables` pattern), so dbt builds in a
  fresh warehouse.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed** (`web_app/src/lib/newsSearch.ts`): news search cards linked a pasted story's Google search as if it were
  the article.
  - Verified by reading `newsToCardFields`: it ignored `metadata.url_kind` and dropped the backend's subtitle.
  - Fix: a `searchLink` flag, and the card's line reads "… · opens a search for the headline". New vitest case.

### 🔵 Nits / suggestions (Minor)
- **Fixed** (`api/routes/news_paste.py`): `save` matched selections by headline only, so a syndicated headline from
  two publishers collided. It is now keyed on publisher + headline, with a new route test.
- **Fixed** (`api/routes/news_paste.py`, `paste_store.held_ids`): `preview` ran the CREATE TABLE DDL. It now reads
  held ids only when `to_regclass` finds the table.
- **Fixed** (`_schema_news_story.yml`): the `state_code` description said null means national, which is wrong for
  pasted state-level rows. Reworded.
- **Fixed** (`ingestion/news/paste.py`): common-word place names ("Mobile phone towers") could tag a place. Words such
  as phone, home and app are now not-place followers, with a test.
- **Open, not in this PR, #3211:** the existing name gate withholds "Walker County Approves $6 Billion Data Center…"
  because `walker` is in `news_given_names`. 3 of the owner's 10 stories are withheld this way: Walker County, Stacey
  Abrams and Sen. Katie Britt. That is a conservative privacy rule working as written. Changing it belongs in its own
  issue.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `feat/3199-news-paste-admin`, `Closes #3199`, and the issue has all four parts. Name changes are on a dated comment; the follow-up is #3211. |
| Conventional Commits | yes | Co-author trailer present. |
| No fabricated data | yes | See scans. |
| New Python in `packages/` | yes | `ingestion.news.paste` and `paste_store`; the endpoints are in `api/routes`. Nothing is added to `scripts/`. |
| dbt for transformations | yes | Python parses the paste text, which is ingestion. Union, dedupe and gate are in dbt. |
| Naming | yes | `state_code`; no `dim_`/`fact_`. |
| Keys | yes | `news_story` keeps its PK, and the FKs to `news_item` and `jurisdictions` stay. `paste_story_id` is checked by a relationships test, because a view can't be an FK target; this is documented on the data-contracts page. The bronze tables have PK `paste_id`, PK `paste_story_id` and an FK. |
| Calendar years | n/a | `story_at` is a `timestamptz` with `story_at_precision`. |
| Scope label matches filter | yes | `?topic=&state=` drive the pickers, the link and the API body together. |
| Match evidence | yes | The preview shows the matched place words and where they were found (headline or snippet). |
| Docs | yes | `web_docs/docs/development/news-paste-refresh.md` (frontmatter, kebab-case), in the sidebar and linked from the admin Guide. The data-contracts page is updated. |
| Telemetry and logging | yes | OpenTelemetry spans on all three routes; loguru in the package. |
| Tests | yes | Parser and place tests on the owner's fixture, route tests (auth, preview, save, syndication), news API tests and vitest. |
| Shared libraries | yes | `packages/ingestion` (1,412 passed) and the `datamodels` ODCS/ODPS tests ran. The one failure was the docs line, now fixed. |

## Test Coverage
- `pytest`:
  - Parser and places: `packages/ingestion/tests/test_news_paste.py`.
  - Routes: `tests/test_api_news_paste.py`.
  - Also run: `tests/test_api_news.py`, `test_api_search_news.py`, `test_api_export_entry_point.py`, the whole
    `packages/ingestion/tests` and `packages/datamodels/tests/test_odcs.py`.
  - All pass after the fixes.
- vitest: `newsPaste`, `newsSearch`, `NewsBlock`, `HomeOutcomesScroller` and `docsLinks` pass. `npx tsc --noEmit` is
  clean. `ruff` is clean on the new files.
- dbt: `dbt ls --select news_story+` shows no downstream models. `dbt build --select stg_news_paste_story news_story`
  passed 38 of 38 on the local warehouse.
- Live check, branch API on :8013 and vite on :5194:
  - Admin preview screenshot (all 10 rows, flagged already saved after the save).
  - Home page for AL data centers shows **7 News**.
- Not tested: a real browser copy from Google in Safari or Firefox, whose paste layout may differ. Lines the parser
  doesn't know are listed as skipped, so a different layout shows up in the preview rather than being guessed.

## Verdict
approve-with-nits. All verified findings are fixed on the branch. Merge once Backend Tests is green on the latest
commit.
