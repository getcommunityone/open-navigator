---
pr: 2086
branch: feat/2080-question-picker
title: "feat(stories): a Question picker on the topic maps, with the key and caption naming the question"
author: johnbowyer
reviewed_at: 2026-12-06
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: a Question picker on the topic maps, with the key and caption naming the question

## Summary
The PR adds a Question menu next to Compare. It sets `?proposition=`, and the map, caption, meetings and links already follow that parameter. Every v4 map's title, subtitle ("Teal = for, red = against: …") and key now name the question shown, including the default question, at the owner's request on 2026-12-06. The reviewer found two real issues: a stale DataStory title memo, and the menu unmounting while the next question loaded. Both are fixed in 95b0fc16. What remains is minor, so the verdict is approve-with-nits.

## Scope of Change
- Files changed:  15 files changed, 223 insertions(+), 34 deletions(-)
- Areas touched: web_app, web_docs
- Commits:
  - 7531afcb feat(stories): a Question picker on the topic maps, with the key and caption naming the question (#2080)
  - 325cd8ac feat(stories): every map's title and subtitle name the question, the default one included (#2080)
  - 95b0fc16 fix(stories): title follows the question without a stale memo or a menu flash (#2080)
- Range reviewed: `7296c710..5c63ce40`

## CI Status
| Check | Status |
|---|---|
| Required checks on the latest commit | Running; merge waits for them to pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Question labels come from the API (`propositions[].label`), and every count is unchanged.
- Personal data and privacy: clean.
- Destructive data changes: none.

## Strengths
- Reuses the existing `?proposition=` plumbing, so the label, the URL and the data move together.
- One shared helper per piece of wording: `questionWords`, `questionCaption`, `questionPositions`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed.** `pages/DataStory.tsx` overview caption `useMemo` didn't depend on the question words, so a title could keep the topic's words after the map switched. It now uses a memoized `chosenWords` in its deps.
- **Fixed.** `hooks/useTopicReading.tsx`: the state-map query had no `placeholderData`, so switching questions unmounted the Question menu and briefly showed the topic's words. It now keeps the previous data, and `chosenQuestion` is set only once the map's data matches `?proposition=`.

### 🔵 Nits / suggestions (Minor)
- The strong verbs ("hates", "loves") are now dropped on the default question too. Intended: the owner asked that every title name its question. The `pickCaption` doc comment is updated to say so.
- A few registry labels read stiffly in a title ("the named program", "the identified budget version"). This is wording in `llm.typesafe.propositions`; worth a copy pass later.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2080 has all four parts; `Closes #2080` |
| Conventional Commits | Yes | Co-author trailers included |
| No fabricated data | Yes | |
| Scope label matches filter | Yes | The title, subtitle and key name the question the data is for. #2085 (an older caption wording under All) is logged separately |
| Docs | Yes | `jev-topic-positions-design.md` |
| Tests | Yes | Menu markup, key wording, subtitle and chosen-question caption |
| Others | n/a | |

## Test Coverage
Ran locally:
- `npx vitest run src`: 1,650 pass.
- `npx tsc --noEmit`: clean.
- `npm run build`: succeeds.

Visual check: the homelessness encampment question on a local preview shows the menu, red states, and the key and title naming the question. The default gun control page didn't finish loading in the preview because the local API timed out; its wording is covered by tests.

## Verdict
**approve-with-nits.** Merge when the required checks are green.
