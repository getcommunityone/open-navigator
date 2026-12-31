---
pr: 5877
issue: 5832
branch: feat/5832-schools-in-search
title: "feat(search): a school's name offers the school and opens its district's page"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 44fbbec391bac1c4c7b1e9975542415564255976
verdict: approve-with-nits
---

# PR 5877: feat(search): a school's name offers the school and opens its district's page

## Summary
Adds `GET /api/lookup/school`, which reads `public_school` and `jurisdictions`, and a card over the search results that opens the page of the district that runs the school. It works in the browser on the local warehouse for one match, for 215 matches and for none. The last commit lets a state be joined with "in", and removes the contradiction between a school's or a town's card and "Nothing found". Verdict: approve with nits.

## Scope of Change
- `api/routes/school_lookup.py`, registered in `api/main.py`, with tests and the generated API types.
- `SchoolsNamed.tsx`, `NothingFound.tsx`, `useSchoolsNamed.ts`, `schoolLookup.ts`, and the order of the cards in `UnifiedSearch.tsx`.
- An index on the school's name in the dbt model `public_school`.
- Docs: `public-schools.md`, `site-navigation.md`. Two pictures.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits
- The index has not been built. Until dbt builds `public_school` again, a lookup reads the whole table: about 0.06 to 0.16 seconds on a busy local database, and 0.5 or more when the table isn't in memory.
- When the search changes the spelling because no record has the words, its note still says "Nothing matched ..." under a school's card. Seen with "O Me-nok Learning Center" in California. `SpellingCorrection.tsx` was not changed here.
- A town joined with "in" ("Lincoln Elementary in Tuscaloosa") finds no school. Only a state is read.
- With "Lincoln Elementary in Alabama" typed, the card is held to Alabama and says so, but the other results stay across the whole country, as the page's own line says.
- 10,607 of 100,237 schools have no school word in their name, and show only when "school" is added.
- The directory writes some names in capitals ("LINCOLN ELEMENTARY SCHOOL"), and the card shows them as they are.
- On desktop, the "Search exact phrase" button is 26 pixels high. It was there before.
- `ruff format --check` with its default width asks for changes in the two new Python files, as it does for 142 of the 167 files in `api/routes`. They are formatted at 140 characters.

## Rules checked
- **Secrets, made-up figures, deleted data:** none found. The heading's number is the count of schools that match, and says so.
- **Privacy:** the lookup reads buildings and offices only, and a test checks that no principal, phone or address is returned. The pictures show no person's name in words.
- **Neutral words:** the card only says what the directory holds.
- **Scope label:** the heading names the state the list is held to, or "across the country".
- **Tests:** each change has one: 69 Python and 56 web tests pass, and the type check passes after the last edit. The order of the cards in `UnifiedSearch.tsx` was checked in the browser only.
- **Lint:** clean on the changed files, except three older `any` errors in `UnifiedSearch.tsx` on lines this PR does not touch.
- **Docs:** both pages changed with the code.
- **Issue:** `Refs #5832`, because the issue's other parts stay open.
