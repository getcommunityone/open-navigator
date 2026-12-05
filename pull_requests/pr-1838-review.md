---
pr: 1838
branch: feat/1834-news-block
title: "feat(news): an \"In the news\" block on the story pages, served only through a name gate"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet, privacy) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: feat(news): an "In the news" block on the story pages, served only through a name gate

## Summary

Closes #1834. News headlines are served on the story pages through gates, as the owner chose. The first review was **request-changes** for two blocking privacy findings. Both are fixed on the branch.

1. **B1.** The transcript name redactor keeps "Given Surname Capitalised" as an entity, so Title Case and ALL-CAPS headlines (most outlets' style) leaked private names, including a crime story and a child's disability.
2. **B2.** Surname-only headlines, names missing from the given-name list, hyphenated names, initials and "Teen <name>" passed.

## The gate now

It lives in the data layer (`macros/news_gate.sql` in the `news_story` mart), so a failing headline never reaches `gold.news_story` or `public.news_story`. The API repeats the same rules (`core_lib/privacy/news_gate.py`) together with the redactor.

A headline is dropped when any of these holds:

- It contains a known first name. The exception is a roster official of the story's state, or a public figure.
- It contains a word that marks a story about an individual (about 95 words: arrested, charged, teen, student, health, religion, immigration and similar).
- It contains an initial before a space.
- It is mostly capitals.
- Its topic is a school topic.
- Its link is not http(s).

## Effect and evidence

- **Counts, by hand:** 178 candidate rows give 135 served rows, or 119 distinct headlines, down from 152.
- **Withheld by rule:**

  | Rule | Rows withheld |
  |---|---|
  | First name | 31 |
  | Individual or incident word | 8 |
  | School topic | 5 |
  | Mostly capitals | 1 |

  The first-name rule also removes place names that are first names (Tyler, Brooklyn, Fort Wayne). That errs toward withholding.
- **Known answers:** `tests/assert_news_gate_known_answers.sql` has 16 cases, including every leak from the review with placeholder names. All 16 match by hand.
- **Python mirror:** the cases are repeated in `tests/test_api_news.py` (28 pass), and the Python layer agrees exactly with the mart on the real rows.
- **Other checks:**
  - `dbt parse` and `dbt ls` are clean.
  - `models.odcs --check` passes, and so do ruff and pytest.
  - vitest passed 1,448 tests on the first round; no web files changed in the rework.

## Scans

- Secrets: clean.
- Fabricated data: clean.
- Personal data: the gate is the subject of this PR. The seeds hold first names only, an aggregate already in the repository (#1468), and incident words. No person is in them.
- Destructive data changes: none.

## Remaining (nits, stated in the docs)

1. A bare surname with no other cue, or a first name absent from the list, can pass. The Jev screen and the incident words make this low risk. The docs say so.
2. The mart excuses officials at state level, and the API does so at place level, which is stricter.
3. The model has not been built (a backup holds `gold`), so the mart's own tests and the known-answer test have not run in dbt. Build it, run `dbt test --select news_story`, then publish.
4. The review's S4 (one place per story when a headline names several) is left as stated in the contract.

## Verdict

approve-with-nits. Both blocking findings are fixed on the branch. Merge when the required checks are green. The publish waits until the model is built and its tests pass locally.
