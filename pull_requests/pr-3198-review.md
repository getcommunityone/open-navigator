---
pr: 3198
branch: fix/3194-plain-reads-info
title: "fix(home): the meeting reads ⓘ in four plain sentences"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5); small copy change, no subagent
verdict: approve
---

# PR Review: fix(home): the meeting reads ⓘ in four plain sentences

## Summary
This PR replaces the eight-sentence reads ⓘ on the home topic maps with four plain sentences, as the owner asked
(#3194). It says how many meetings we listened to, what a colour means for the question shown, how the other places are
shaded, and that quotes are checked word for word. The function signature is unchanged and the count still comes from
`meetings_read`. Each sentence matches the colouring rule in `map-colour-rule.md`: at least 5 sided meetings for a full
colour, and a meetings ramp for the rest. Verdict: approve.

## Scope of Change
- Files changed: 3 (+35 / -51)
- Areas touched: web_app / web_docs
- Commits: 6e4e550f6 fix(home): the meeting reads ⓘ in four plain sentences (#3194)
- Range reviewed: `origin/main..6e4e550f6`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. The only number is `meetings_read` from the API and the `POSITION_FLOOR` constant (5),
  which is the rule itself, not data.
- **Personal data:** clean.
- **Destructive changes:** clean.

## Strengths
- The wording reads plainly.
- The tests cap the ⓘ at four sentences and assert that the jargon and the second count are gone, so the long version
  can't creep back.
- The zero-reads case reads naturally ("We haven't listened to any meetings … yet").

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- **`mapMeetings` is now unused** inside `readsBasis` (`questionReads.ts`). It's kept so callers don't change. It can
  be dropped from the callers in a later tidy-up.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/3194-…`, `Closes #3194`, issue has the four parts |
| Conventional Commits | ✅ | With co-author trailer |
| No fabricated data | ✅ | Scan clean |
| Plain words up front (AGENTS.md) | ✅ | The point of the change |
| Prove every claim | ✅ | Each sentence matches the colouring code and its doc |
| Docs | ✅ | `map-colour-rule.md` updated in the same PR |
| Tests | ✅ | New tests fail against the old text |

## Test Coverage
- `npx tsc --noEmit`: clean.
- Full `npx vitest run`: 2435 passed, 0 failed.
- Not seen in a browser.

## Verdict
**approve**. Merge when the required checks are green on the latest commit.
