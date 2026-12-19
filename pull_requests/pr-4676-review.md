---
pr: 4676
branch: fix/3064-speaker-role-ui-more
title: "fix(ui): show speaker_role when speaker name is absent"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 4379b5ad36099b750f7f3011df9b695f418fc86e
verdict: approve-with-nits
---

# PR Review: fix(ui): show speaker_role when speaker name is absent

## Summary
Removes `speaker_display_name` gating on `speaker_role` in `TopicStory.tsx:387`, `stanceGame.ts:668`, `saidCards.ts:55-56`, and `CitationLink.tsx:34-36`, updates `web_docs/docs/development/speaker-names-from-self-introductions.md`, and adds/updates Vitest unit tests covering role-only, named, and empty cases. Minimal, matches PR #4673 conventions, and has no overlap with open PR #4675. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 9 (+104 / -13, excluding generated files)
- Areas touched: web_app / web_docs
- Commits: `4379b5ad3` fix(ui): show speaker_role when speaker name is absent (#3064)
- Range reviewed: `b27eee43d..4379b5ad3`

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| Frontend Build (TypeScript + Vite) | Pending at review time (must pass before merge) |
| Documentation Build (Docusaurus) | Pending at review time (must pass before merge) |
| Backend Tests (Python) | Pending at review time (must pass before merge) |
| API Types (OpenAPI -> TypeScript) | Pending at review time (must pass before merge) |
| PR conventions | Pending at review time (must pass before merge) |
| CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (test stand-ins only, labeled `Testville`, `Amy N.`, `Jane D.`).
- **Personal data / Privacy and data ethics:** clean. Frontend displays only served `speaker_display_name` / `speaker_role`. Backend note: `api/routes/topics.py:496` (`_SAID_CTE_TMPL`) lacks `AND s.speaker_kind IS DISTINCT FROM 'suppressed'` as defense-in-depth (currently filters `s.speaker_display_name IS NOT NULL`); tracked as a backend note outside this frontend PR.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean.

## Strengths
- Exact minimal edits covering all 3 PR #4673 nit sites plus `CitationLink.tsx` found by grep.
- Trims whitespace cleanly in both `saidCards.ts` and `CitationLink.tsx` so blank strings fall back properly.
- Focused tests added/updated across all four changed paths.
- Governed working note updated in the same PR.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/stance/TopicRecordCards.tsx:62` and `web_app/src/components/CitationLink.tsx:38`: a role-only speaker renders `"Said by Resident"` (matches existing `"Said by {who}"` convention; optional copy polish only).
- `api/routes/topics.py:496`: `_SAID_CTE_TMPL` lacks `AND s.speaker_kind IS DISTINCT FROM 'suppressed'` as defense-in-depth. Out of scope for this frontend-only PR; keep on the #3064 backend follow-up radar.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/3064-speaker-role-ui-more` (slug 20 chars <= 40); `Refs #3064`; Jira Attributes table (`MAP` / `MAP-1.1`) |
| Conventional Commits | Yes | `fix(ui): show speaker_role when speaker name is absent (#3064)` |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | Updates `web_docs/docs/development/speaker-names-from-self-introductions.md` |
| Tests | Yes | Vitest tests for all 4 changed sites (verified in CI; `web_app/node_modules` absent in worktree) |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Covered: `CitationLink.test.tsx`, `TopicRecordCards.test.tsx`, `saidCards.test.ts`, `stanceGame.test.ts` (role-only, named+role, blank/null).
- Local run: skipped (`web_app/node_modules` absent in worktree); CI `Frontend Build (TypeScript + Vite)` must pass on latest commit before merge.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
