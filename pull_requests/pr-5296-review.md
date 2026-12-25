---
pr: 5296
branch: fix/5295-news-name-filter-business-names
title: "fix(news): let reviewed business and building names through the name filter"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator (Claude Code)
head_sha: 52fd70734a76048de81a1d6a5d41542faeafb782
verdict: approve-with-nits
---

# PR Review: fix(news): let reviewed business and building names through the name filter

## Summary
A short reviewed list of exact phrases ("rural king", "benjamin barnes ymca") stops the headline name gate reading the
words inside them as a person's name, in both the dbt macro and `core_lib.privacy.news_gate`. The same word elsewhere in
a headline is still withheld, and the two layers agreed on every case tried. No realistic headline naming a private
person was found that now passes. One contrived hyphen case does, and the new seed must be loaded at merge.

## Scope of Change
- Files changed: 10 (+91 / -9)
- Areas touched: dbt_project, packages/core-lib, tests, web_docs
- Commits: `52fd70734` fix(news): let reviewed business and building names through the name filter
  (plus the bot's `84d384410` docs(pr-5296): auto-write rubric review)
- Range reviewed: `d795175dc..52fd70734`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | skipped (no frontend change) |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |
| Trusted author | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean.
- Personal data: clean. The excuse covers only the matched span. The only local bronze headlines holding either phrase
  (three, about the store and the building) name no private person. The test headlines use placeholder names.
- Destructive data changes: clean (one new three-line seed).

## Strengths
- Excuses words, not whole headlines, so "Rural King manager John King arrested" stays withheld.
- The withheld-term, initial, capitals and school rules still read the full headline.
- A drift test keeps seed and Python list identical and limits phrases to letters and spaces, so they are safe to join
  into a regex.
- An empty seed leaves the headline whole (`coalesce`), and the aggregate CTE cannot drop rows in the cross join.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/core-lib/src/core_lib/privacy/news_gate.py` (`_NON_PERSON_RE`) and `dbt_project/macros/news_gate.sql`
  (`non_person`): a hyphen counts as a word boundary, so "Rural King-Smith speaks at council" now passes (verified in
  Python; it was withheld for "king"). It needs a surname joined straight onto a listed phrase, which is very unlikely.
  A fix would refuse a match touching a hyphen, the same way in both layers.
- Merge step: `news_story` and `place_local_news` now need the relation `news_non_person_names`. A build of either that
  doesn't include the seed fails until `dbt seed --select news_non_person_names` has run. The PR body says so; run it
  right after merging.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Closes #5295`, four parts, story CIV-6.2 |
| Conventional Commits | yes | co-author trailer present |
| No fabricated data | yes | |
| New Python in `packages/` | yes | |
| dbt for transformations | yes | |
| Keys | n/a | seed is not exposed in `public`; `phrase` is unique and not null |
| Content safety and privacy tests | yes | withheld cases tested |
| Docs | yes | data stories guide and news design page |
| Tests | yes | |
| Shared libraries | yes | see below |

## Test Coverage
- Run locally: `tests/test_api_news.py` and the related privacy tests found beside it, 111 passed; `ruff check` on the
  changed Python, clean.
- The known-answer test was rendered from the real macro and run as a read-only SELECT on the local warehouse, with
  seeds inlined and placeholder place and official tables: no wrong cases.
- Extra adversarial headlines (possessive, double space, non-breaking space, punctuation between the words): SQL and
  Python both withheld each one.
- `dbt ls --select news_non_person_names+` parses and reaches `news_story`, `place_local_news`, their tests and both
  `place_local_news` unit tests.
- Not run: the dbt build and dbt tests themselves (the seed isn't loaded).

## Verdict
**approve-with-nits.** Nothing must change before merge. Load the seed right after merging.
