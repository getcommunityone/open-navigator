---
pr: 3879
branch: fix/3357-keep-place-names
title: "fix(dbt): serve place and business names in meeting transcripts, keep private names redacted"
author: jcbowyer (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: data-dbt-specialist reviewer subagent and coordinator
verdict: approve
---

# PR Review: fix(dbt): serve place and business names in meeting transcripts, keep private names redacted

## Summary
The PR adds the words of each meeting's rule-found and gazetteer-found place, organization, project and road mentions
to that meeting's transcript allowlist. That serves "Northport Shore" instead of "[name]". The SQL is sound. The
privacy model is not: the allowlist works on single words for every turn of the meeting, so a surname inside a business
or feature name frees that surname alone in residents' turns. Request changes. The PR stays open and on hold.

## Scope of Change
- Files changed: 3 (mart, new singular test, docs)
- Areas touched: dbt_project, web_docs
- Commits: 29ac0e4 fix(dbt): serve place and business names in meeting transcripts, keep private names redacted
- Range reviewed: `origin/main...29ac0e4`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending; the PR carries `hold: dbt rebuild` |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean.
- **Personal data: finding 1 below.**
- Destructive data changes: none.

## Strengths
- The joins are correct: all text keys, one row per turn, no fan-out.
- `official_words` picks up the new words through the materialized `meeting_words`.
- NER mentions are excluded from the words that get freed. They are kept for the person subtraction, which is the
  conservative choice.

## Findings
### 🔴 Blocking (Critical)
1. **A lone surname inside a business, feature, project or road name is freed in residents' turns.**
   - Where: `meeting_reading_turn.sql`, the `mention_word_raw` and `mention_words` CTEs.
   - Rule (c) of `mr_name_scan` treats a lone capitalised word on the allowlist as safe. The new words apply to every
     turn of the meeting.
   - Example: with "Johnson Park" or "Smith Properties LLC" in the meeting, a resident's "my neighbor Johnson" is
     served unmasked. A full "Bob Johnson" is still flagged, because "Bob" fails the run.
   - The person-word subtraction doesn't close the gap. It only removes words the extractor tagged as a person, and it
     leaves out heard speaker names.
   - How it was verified: by tracing `patterns.py` (the ORG_RE, FEATURE_RE, PROJECT_RE and ROAD_RE patterns) against
     the macros.
   - **Fix (next slice):**
     - Protect whole mention phrases instead of single words. Before the scan, swap each mention phrase found in the
       turn for a lower-case placeholder, then put it back after the redaction. "Johnson Park" is then served, but a
       lone "Johnson" is still masked.
     - Add a negative fixture: a lone surname from a business or road mention stays redacted in a resident turn.
     - Also subtract every heard speaker name, of any role.

### 🟡 Should fix (Important, non-blocking)
- The test only checks that the three terms survive, and only in one meeting. It needs the privacy assertion above.

### 🔵 Nits / suggestions (Minor)
- Filter mentions by kind and method before the lateral split.
- Drop words shorter than three letters and stop words from the array, because `= any(array)` runs per token.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/3357-…` |
| Conventional Commits | ✅ | |
| dbt for transformations | ✅ | |
| Privacy (AGENTS.md) | ❌ | Finding 1 |
| Docs | ✅ | Needs updating with the phrase-level rule |
| Tests | ⚠️ | No negative case |

## Test Coverage
`dbt parse --no-partial-parse` passes. Nothing ran against a database, because there is no warehouse in the cloud
session.

## Second pass (2026-12-16)
Finding 1 is fixed. The allowlist change is gone. `int_meeting_reading_turn_phrase` lists whole phrases per turn, and the
mart sets them aside before the name scan and puts them back after it, so a lone "Johnson" beside "Johnson Park" is still
masked.
- Phrases that can be a person are left out: a given name before the last word, an overlap with a person the meeting
  mentions, or a word of any speaker's heard name. So are a resident's road, church, school and clinic.
- Negative fixtures: `assert_meeting_reading_turn_phrase_fixtures` (10 cases, same macros as the mart) and the unit test
  `turn_phrase_frees_places_never_people`.
- A sample of 330 of the 2,991 phrases held parks, roads and businesses, and no person's name. "Reverend Dr" (read as a
  Drive) was the one bad find; phrases ending in Dr or St are now left out.
- "Northport Shore" and "River Run Retreat" were not mentions at all, so the first version would have failed its own
  test. The extractor now reads Shore and Retreat as places ("Council Retreat" is not one).

- Built on the warehouse 2026-12-16: 5,359 turns may show a phrase; 369,884 turns served, the same number as before.
  Reading about 100 names now shown in residents' turns found no person's name, and one home address on a street named
  like a place ("... Trail"). A name right after a number now stays masked (62 turns), with a fixture. After the
  rebuild 9 official or staff turns still have one, all read: highways, agencies and business addresses, no home.

## Verdict
**approve**
