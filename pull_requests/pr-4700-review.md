---
pr: 4700
branch: feat/4677-body-member-speaking
title: "feat(bodies): show how many read meetings each official spoke in"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: b6674542cf514ad8f9c9e48e9daf01005c9b0ffd
verdict: approve-with-nits
---

# PR Review: feat(bodies): show how many read meetings each official spoke in

## Summary
Adds the rules-only official turn-to-roster matcher `int_meeting_turn_roster_match` (no model, no paid call, no voiceprint; excludes flagged/student/public turns; strips generational suffixes; leaves ambiguous surnames unmatched), the contracted mart `body_member_speaking` (PK `(governing_body_id, body_membership_id)`, FKs `body_membership_id` and `jurisdiction_id`, `share_spoke` null when `meetings_read < 20`, two-role members share counts via `person_key`), ODCS/ODPS contracts, `publish_public_serving.sql` and `sync_public_to_neon.py` registration, optional `meetings_read`/`meetings_spoke` fields on `BodyMember` with missing-table fallback, regenerated `api.types.ts` (`+10` lines), `MemberCards` UI rendering `"Spoke in X of Y meetings we've read"` + `HowCalculated` (`ⓘ`) only when `meetings_read >= 20`, unit tests, and `web_docs/docs/development/body-member-speaking.md`. Verdict: **approve-with-nits** (do not merge until live `hosting.dbt_guard` build + tests pass, the 30-turn Tuscaloosa audit is recorded on `#4677`, and CI is green).

## Scope of Change
- Files changed: 17 (+884 / -6, including generated `api.types.ts` `+10`)
- Areas touched: dbt_project / packages/hosting / api / web_app / tests / web_docs
- Commits:
  - `1320c9a6c` feat(bodies): add rules-only official speaking counts (#4677)
  - `2f032ad55` Merge remote-tracking branch 'origin/main' into feat/4677-body-member-speaking
  - `b6674542c` chore(contracts): publish body_member_speaking and sync api.types.ts (#4677)
  - Adjacency guard follow-up: `and s.turn_no = s.prev_turn_no + 1` in `roll_call_match` and `chair_call_match`

## CI Status
| Check | Status |
|---|---|
| Trusted author / PR conventions / CI - Build & Test / CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (plain counts from matched turns; hidden below 20 read meetings; test stand-ins labeled `Testville`).
- **Personal data / Privacy and data ethics:** clean. Excludes `student`, `public`, and flagged turns/runs; matches public officials only; no voiceprints, no paid model calls, no inferring members on unrostered committees.
- **Nonprofit and neutral:** clean (plain record count, never a rating/score/ranking).
- **Destructive or bulky data changes:** clean.

## Strengths
- Exact match to `#4677`'s Contract across intermediate, mart, ODCS/ODPS, serving/sync, API, `api.types.ts`, UI, and docs.
- Clean `UndefinedTableError` / `UndefinedColumnError` fallback in `governing_bodies.py` for pre-`#4677` serving copies.
- Properly deduplicates two-role members via `person_key` and enforces the 20-meeting minimum in both SQL (`share_spoke`) and UI (`speakingLine`).
- Zero overlap with PR #4697, #4698, or #4699.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- `dbt_project/models/intermediate/int_meeting_turn_roster_match.sql`: `lag()` runs over `kept` (after dropping flagged/student turns), so `prev_turn_no` could bridge across a dropped turn. **Addressed in follow-up commit:** added `and s.turn_no = s.prev_turn_no + 1` in both `roll_call_match` and `chair_call_match`.
- Live `dev` `hosting.dbt_guard` build/tests and the 30-turn Tuscaloosa hand-check (>= 95% right) recorded on `#4677` are pending; do not merge before both pass.

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/marts/_schema_body_member_speaking.yml`: optional dbt invariant test verifying `(meetings_read < 20 and share_spoke is null) or (meetings_read >= 20 and meetings_spoke <= meetings_read)`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4677-body-member-speaking` (slug 20 chars <= 40); `Closes #4677`; Jira Attributes table (`CORE` / `CORE-4.1`) |
| Conventional Commits | Yes | All commits follow Conventional Commits |
| Keys & contracts | Yes | Enforced contract, composite PK, FKs to `body_membership` and `jurisdictions` |
| ODCS / ODPS & API types | Yes | `models.odcs --check` passed (`214` contracts); `api.types.ts` `+10` lines |
| Serving & sync | Yes | Registered in `publish_public_serving.sql` (matching `body_recent_speaker`) and `sync_public_to_neon.py` |
| Docs | Yes | Adds `web_docs/docs/development/body-member-speaking.md` and links from `governing-bodies.md` |
| Tests | Yes | `pytest` `9 passed`, Vitest tests added (CI verifies `tsc` / Vite / Vitest) |
| Author trust | Yes | `jcbowyer` |

## Test Coverage
- Reported locally: `pytest tests/test_api_governing_bodies.py` (`9 passed`), `ruff` clean, `dbt parse --no-partial-parse` exit 0, `models.odcs --write && --check` (`214` contracts).
- Pending: `Frontend Build (TypeScript + Vite)` (CI), live `hosting.dbt_guard` build + dbt tests, and 30-turn Tuscaloosa hand-check on `#4677`.

## Verdict
**approve-with-nits** — Do not merge until live `hosting.dbt_guard` build + tests pass, the 30-turn Tuscaloosa audit is posted on `#4677`, and all required CI checks are green on the latest commit.
