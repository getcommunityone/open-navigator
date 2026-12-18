---
pr: 4497
branch: docs/4493-neutral-words
title: "docs(agents): no strong or loaded words in our own voice, for neutrality"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator (Claude Code, Opus 5.5); small text-only change, no subagent
verdict: approve
---

# PR Review: docs(agents): no strong or loaded words in our own voice, for neutrality

## Summary
Records the owner's 2026-12-17 decision (#4493) as a standing rule: no strong, emotional or loaded words, and no verdict
for a whole place, in the site's own voice; every lean is said as a count of what was recorded. The rule is in
`AGENTS.md`, it is 🔴 Blocking in the review rubric, and the neutrality page lists plain replacements. One public API
field description and a code comment no longer say "America hates data centers". The change is text only, matches the
headline behaviour already merged in #4436 (#4419), and narrows "wants" to whole-place verdicts so the current story
titles ("residents who spoke wanted limits on…") comply. One stale doc was found in review and fixed on the branch.
Verdict: approve.

## Scope of Change
- Files changed: 6 (+34 / -7, excluding generated `web_app/src/lib/api.types.ts`)
- Areas touched: agents, web_docs, api (description text and a comment), web_app (generated types)
- Commits:
  - 7f7ab3561 docs(agents): no strong or loaded words in our own voice, for neutrality (#4493)
  - 08af5bd97 docs(stories): mark the data center "hates" headline decisions as replaced (#4493)
- Range reviewed: `c3d543582..08af5bd97`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass (on 7f7ab3561) |
| Documentation Build (Docusaurus) | pass (on 7f7ab3561) |
| Backend Tests (Python) | pass (on 7f7ab3561) |
| API Types (OpenAPI -> TypeScript) | pass (on 7f7ab3561): the hand-edited description matches the generated schema |
| PR conventions | fail on 7f7ab3561: no review file yet. This file fixes it. |
| Write pull_requests/pr-N-review.md | fail: a repository rule ("Changes must be made through a pull request") rejects the bot's push to `docs/*` branches, so this review was written by the coordinator instead |
| Docker Build Test | skipped (no Docker files) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (pre-commit secret and private-key hooks passed; no keys, tokens or URLs with credentials).
- Fabricated data: clean. The only numbers are the example "70 of the 90 meetings", which is the reviewers' real Flock
  count (70 of 90 meetings against, 2026-12-17), in docs, not a served path.
- Personal data: clean. No people named.
- Privacy and data ethics: clean.
- Nonprofit and neutral: this PR strengthens the rule; nothing in it takes a side.
- Destructive or bulky data changes: none.

## Strengths
- The rule says what to write, not only what to avoid: neutral verbs and an example sentence with its count.
- It covers every surface the neutrality rule covers (headlines, alerts, newsletters, chat and AI answers, prompts, API
  docs), and keeps quotes in the speaker's own words.
- The rubric bullet makes it enforceable in review, matching how #4310's rules are enforced.
- It was checked against the merged #4419 titles, so the new rule doesn't make the current site non-compliant.

## Findings
### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None open. Found and fixed on the branch:
- `web_docs/docs/development/data-center-meeting-lean.md:141` described `aligns_with_title` with "the story says
  'America hates data centers'", the same field this PR rewords, and its "headline gates" and "one title" decisions
  still read as current. Verified by reading the file against `storyCaption.ts` on main. Fixed in 08af5bd97: the field
  text now matches the API description, and both decisions carry a dated "Replaced on 17 Dec 2026" line (the original
  record is kept, per `AGENTS.md`).

### 🔵 Nits / suggestions (Minor)
- `api/routes/data_centers.py` has 10 ruff errors (import order, quoted annotations, `Query` in defaults). All 10 are on
  `main` too; this PR changes only a comment there. Not for this PR.
- `story-statements-where-you-sit.md:68` still shows "America hates data centers." in its table of statements; lines
  62-63 of the same page already say #4419 replaced it, so it reads as history. Fine as is.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `docs/4493-neutral-words`; `Closes #4493`; the issue has Problem, Done when, Contract, Read first, and a `Story:` line (filed in Jira) |
| Conventional Commits | Yes | Both commits, with co-author trailers |
| No fabricated data | Yes | Scan above |
| New Python in `packages/` | n/a | Description text and a comment only |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label / Match evidence | n/a | |
| Docs | Yes | Changes under `web_docs/docs/development/`; frontmatter unchanged; no new root `.md` |
| Telemetry and logging | n/a | |
| Tests | n/a | No behaviour change; API Types confirms the schema text matches |
| Shared libraries | n/a | |
| Agent-rule change | Yes | Records the owner's own words from 2026-12-17 ("put it in AGENTS.md"); merging on the owner's standing instruction for rule edits that record their own ask |

## Test Coverage
No behaviour change. `ruff check` on the two Python files: `topic_related_bills.py` clean; `data_centers.py` has the same
10 errors as on `main`. API Types passed on 7f7ab3561, so the edited `api.types.ts` description matches the regenerated
schema. Documentation Build passed; the doc edit in 08af5bd97 adds two links to existing pages.

## Verdict
approve. Nothing blocking. Merge once PR conventions passes with this file on the branch.
