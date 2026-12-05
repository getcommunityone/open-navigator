---
pr: 1780
branch: fix/1769-map-key-plain-words
title: "fix(stories): the state map's key, hover line and note are in a reader's words"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): the state map's key, hover line and note are in a reader's words

## Summary

The PR closes #1769. The owner said of the Alabama map's key, "regular people will not understand this". The key, the
line under the map and its note used our terms for how the data is made ("Public captions: for wording", "for-cue",
"stance on record"). They are reworded, and the strings moved to a module held by tests. The reviewer read each new
sentence against what its count means, and found nothing blocking. It found three things worth fixing: older lines of
the guide still quoted the old key, one new note said more than the data, and the data tables' headings had not
followed the key. All three are fixed on the branch. A fourth point, the hover line's "words of support", is a stated
choice.

## Scope of Change

- Files changed: 11 (+241 / -57) when reviewed, 11 (+249 / -65) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges and the bot's review file): the change, a design page row (taken out again when `main` was
  merged in), the review's fixes
- Range reviewed by the subagent: `origin/main`..df11200c. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit's code: `npx tsc --noEmit` clean; `npx vitest run` 158 files and 1,388 tests pass;
`npx eslint` on the changed source files has no errors and the 7 warnings `main` already has in those files.

In a browser, before the review's fixes, a dev server of the branch reading the live API, 1440 x 900, December 4, 2026:
the Alabama map's key, its note, the line at rest and the line for Marshall County read as the PR says, and a
screenshot was looked at by hand. The review's fixes change two table headings and one note that Alabama does not show;
they were not looked at in a browser.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No figure changes; the hover line names only the counts that are served and
  are not 0. Finding 2 was a sentence wider than its data, and is fixed.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- "Words of support" is literally what the count is: a comment whose text matched a term of support
  (`stance_shape = 'clear_for'` with a matched term, from a seed list; no model). The key does not say "for data centers".
- "Only officials' position is known" is true to the set it colors: counties with no sorted comment, no counted speaker
  and no public-against reading, and some official reading. A county whose comments could not be sorted can be purple
  while its line says "with no clear side", and that is not a contradiction.
- "Officials' position is not known." is said only where the place has comments and no official reading.
- More sorted comments than comments cannot produce a negative count, and the API cannot send such a row.
- No test or browser check asserts an old string, and no reader-facing string in the map still says "cue" or "caption".

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking): fixed on the branch

1. **Four older lines of the guide still quoted the old key.** `guides/data-stories.md` gave "Meetings, no stance on
   record", "No meetings on record" and "Public mostly opposed, no speakers counted" as the key's words in other
   sections, so the page contradicted its own new table. **Fixed:** each line quotes the new words.
2. **"No one's side is known in Alabama yet" was wider than the data.** The note is shown when no speaker's side and no
   sorted comment is known. Officials' positions can be known on the same screen, and the key can show "Only officials'
   position is known". **Fixed:** "No speaker's side is known in Alabama yet."
3. **The data tables' headings had not followed the key.** The issue asks for the same words in the table. The county
   table and the home map's table still headed columns "Public mostly opposed (meetings)" and "Officials sided against
   the public (meetings)". **Fixed:** "Meetings where the public was mostly against" and "Meetings where officials sided
   against the public", in both tables.

### 🔵 Nits / suggestions (Minor)

1. **The hover line says "with words of support" with no caveat beside it.** A comment such as "I support the
   moratorium" counts there, and a reader of the line alone could take it as support for data centers. The note under
   the key says exactly this, and the phrase is "words of support", never "for data centers". Kept as a stated choice:
   a caveat in every hover line would make the line the owner found unreadable longer again. Whether the map should
   color by these word matches at all is a question for #1677 (one measure for the headline and the maps).
2. **The sentence about software reading the transcript is a second note**, shown only where a reading colors or
   outlines a county. The issue asked for it in "the note". It is shown wherever it applies. Left.
3. **The line clamps an impossible row and the color bands do not** (more sorted comments than comments). The API
   cannot send one. Left.
4. **Other screens still say "no meetings on record"** in a headline or an empty state (`TopicStory.tsx`,
   `DataStories.tsx`). They are sentences of their own, not the key's entries. Left, and said in the PR.
5. **The table's count cells print a 0.** A table cell is not a sentence, and it was so before. Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1769-map-key-plain-words`; `Closes #1769`; a dated comment on the issue records the changed strings |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | No 0 stated in the hover line; finding 2 fixed |
| Scope label matches filter | Yes | Unchanged: the map's title and the line under it name the place as before |
| Docs | Yes | `guides/data-stories.md` (the key's table and the older lines), `development/chart-title-and-legend-rule.md`; the design page's row goes in with the other December 4 fixes, in one docs change, so the open pull requests don't each edit the same line |
| Tests | Partly | `countyMapWords.test.ts` holds every string and the no-0 rule; it was written with the module and not watched failing first |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Front end and docs only |

**Issue #1769 "Done when":** every entry of the key, the hover line and the note in plain words (met); the hover line
states no 0 (met); the note says a color is a comment's tone and that software read the transcript (met, in two notes);
the same words on every map that draws the entry (met, through shared constants); the `aria-label` and the tables'
headings use the same words (met after the review); tests pin the strings and the guide lists them (met).

## Test Coverage

Unit: every string, the absence of our own terms in them, and the hover line for one comment, many, all of one kind, an
impossible row and each official reading. Browser, by hand: Alabama's key, note and hover line. Not covered: the tables'
headings and the other notes in a browser; Firefox and WebKit (strings only); a phone.

## Verdict

approve-with-nits. The three Important findings are fixed on the branch. Merge when the required checks are green on
the head commit.
