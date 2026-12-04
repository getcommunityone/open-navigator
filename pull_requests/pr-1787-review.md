---
pr: 1787
branch: fix/1781-strong-verb-one-rule
title: "fix(stories): one rule for \"hates\" and \"loves\" at every level: not where most recorded votes went the other way"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): one rule for "hates" and "loves" at every level: not where most recorded votes went the other way

## Summary

The PR closes #1781. The owner asked that "hates" not be used at the national level where it is not true, with the
nuance a state's title already has. The home page read "America hates data centers." while 7 of the nation's 12
recorded decisions went for data centers, and Alabama, on one such decision, read "is divided on". A strong verb now
gives way to "is divided on" when more of the scope's recorded decisions went the other way than the public's way.

The reviewer walked the title picker for eight sets of inputs and found the new rule true to each. It found nothing
blocking and four things worth fixing: a town could still be shown its state's title with "hates" where the state's own
page says "is divided on"; the docs said "more than half of the decisions" where the code counts only decisions that
went one way or the other; nothing said that one decision is enough; and the story's "fever pitch" line still stood
under one "mostly opposes" title. All four are handled on the branch, the first with a follow-up for the API.

## Scope of Change

- Files changed: 6 (+148 / -10) when reviewed, 7 (+187 / -19) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges and the bot's review file): e989572b (the change), then the review's fixes
- Range reviewed by the subagent: `origin/main`..e989572b. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit's code: `npx tsc --noEmit` clean; `npx vitest run src/utils` 93 files and 1,006 tests pass;
`npx eslint` on the changed files clean.

In a browser, before the review's fixes, a dev server of the branch reading the live API, 1440 x 900, December 4, 2026:
`/` reads "America is divided on data centers." with the line every divided place has; `/?state=AL` reads "Alabama is
divided on data centers." as before; `/?state=GA` reads "Georgia hates data centers." (37 of 45 meetings). The review's
fixes change a town's borrowed title and an older server's subhead, which were checked by unit test only.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Every count in a basis line comes from the served facts; the tests' figures
  are stand-ins and stay in tests. No sentence states a 0.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- For the nation's figures the result is what the record says: public against in 283 of 341 meetings, 7 of 12 decisions
  for, title "is divided on", basis ending "Recorded votes went the other way: 7 of 12 decisions with a recorded vote
  went for data centers."
- Votes that went with the public, and an even split, leave the strong verb.
- "Loves" gives way the same way, and the basis then says the decisions went against.
- Only data centers have recorded votes, so for every other topic the new test does nothing, and a topic without the
  strong verbs keeps the two-thirds rule.
- An older server, which sends no count of decisions by side, behaves as before.
- No other reader of the title's kind changes behaviour, and no browser check expects the old title.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **A town could be shown "Texas hates data centers." where Texas's own page reads "is divided on". Fixed for the
   strong verb; the rest is #1807.** A town with too few meetings is shown its state's conclusion. The facts sent for
   that carry the state's meetings but not its recorded decisions, so the check cannot run from the town's page. A
   borrowed title now never takes a strong verb: it reads "mostly opposes" or "mostly supports". A town can still read
   "mostly opposes" where its state reads "is divided on"; closing that needs the API to send the broader scope's
   decisions (#1807).
2. **The docs said "more than half of the scope's decisions with a recorded vote". Fixed.** The code compares the
   decisions that went for the topic with those that went against; a decision that went neither way is in neither count.
   The docs, the comment and the note under the map now say so ("no more recorded decisions went the other way than went
   that way"). The basis sentence's own wording ("7 of 12 decisions with a recorded vote") is older (#1290) and is not
   changed here; with decisions that went neither way it would understate the total, which the docs now state.
3. **Nothing said that one decision is enough. Stated; a minimum is the owner's choice.** Three decisions for and two
   against turn a title earned on 20 meetings into "is divided on", and one decision already did so for any title
   (Alabama). The docs now say there is no minimum and that one is open to the owner. The pull request says the same.
4. **The "fever pitch" line still stood under "America mostly opposes data centers." on the older rule's path. Fixed.**
   That title (for a server that sends no split) now gets the plain line every place gets, and a test holds it.

### 🔵 Nits / suggestions (Minor)

1. **A comment block sat on the wrong function** in `stanceEvidence.ts`. Fixed.
2. **Alabama's figures in the docs table come from the live API**, not from a test. They are dated. Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1781-strong-verb-one-rule`; `Closes #1781`; follow-ups #1786 (a related bill "agrees with the title") and #1807 |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | A title now claims less where the record points two ways |
| Scope label matches filter | Yes | Unchanged: the title names the scope in effect, or the broader scope by name |
| Docs | Yes | `development/story-captions.md` (a dated decision with the owner's words), `guides/data-stories.md`; corrected in review. The design page's row goes in with the other December 4 fixes, in one docs change |
| Tests | Yes | Written first and watched failing, for the change and again for the review's fixes; two older tests that held the old outcomes are updated with the reason |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Front end and docs only |

**Issue #1781 "Done when":** one rule at every level (met on a place's own page; a borrowed title is held to the weaker
verb until #1807); the nation reads "is divided on" with the votes in its basis (met); "fever pitch" only under "hates"
(met after the review); Alabama and titles without a strong verb unchanged (met, except a borrowed title that had a
strong verb); the note states the whole rule (met); tests for the nation, a state and votes that agree (met); the
decision is recorded with its date (met). The overflow named in the same message is not part of this pull request.

## Test Coverage

Unit: the nation, a state, "loves", votes that agree, an even split, a title without a strong verb at three fifths and
four fifths, a town's borrowed title, the subhead under three titles, the note's words. Browser, by hand: the home page
for the nation and two states. Not covered: a town's page in a browser; a topic other than data centers (none has
recorded votes).

## Verdict

approve-with-nits. Findings 2 to 4 are fixed on the branch, finding 1 is fixed for the strong verb with #1807 for the
rest. Merge when the required checks are green on the head commit.
