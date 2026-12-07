---
pr: 2249
branch: feat/2246-openpublica-jev-haiku-rewrite
title: "feat(llm): Jev right-meeting screen and Haiku batch rewrite for Open Publica meetings"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: claude-opus-5-5
head_sha: 7c64035726b7b5b700e929a02232d59d20ec291c
verdict: approve-with-nits
---

# PR Review: feat(llm): Jev right-meeting screen and Haiku batch rewrite for Open Publica meetings

## Summary

Adds `llm.openpublica.jev_screen` (a Jev screen of each Open Publica transcript, with a per-meeting "is this the
meeting the title names" question) and `llm.openpublica.rewrite` (a Haiku Batch API rewrite of each Open Publica
summary in our own words, with a code-level house-number strip). Both are package CLI modules, write to bronze with
explicit PKs and FKs, log usage to `bronze_llm_call`, and were tested on 50 meetings each (~$0.04 Jev, ~$0.10 Haiku).

## Scans

- Secrets: none. Fabricated data in a served path: none (nothing is served yet). Personal data: the prompt forbids
  naming private people, children and house numbers, and code strips house numbers. Destructive data changes: none
  (CREATE IF NOT EXISTS, ADD COLUMN IF NOT EXISTS, upserts).

## Findings (all fixed in fdf789f3)

1. 🟡 The house-number strip removed one-digit counts ("3 Court Street cases"). Now needs 2+ digits; each row stores
   `house_numbers_removed`. Contract change logged on #2246.
2. 🟡 `submit` created the paid batch before the tables existed. Tables are now committed first, and the batch id is
   logged as soon as it exists.
3. 🟡 `collect` logged usage before its commit, so a re-run after a crash could double-count. Usage is now logged
   after the commit.
4. 🔵 `collect` now creates the tables before reading them.

## Nits (not fixed)

- `right_meeting_p` is the max over chunks; a min could also be stored if mixed recordings turn up.

## Checks

- `pytest packages/llm/tests/test_openpublica_*.py`: 18 passed. `ruff check`: clean.
- No full run starts from this PR: both full runs wait for the owner's yes.
