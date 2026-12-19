---
pr: 4690
branch: feat/1158-decision-map-geoid
title: "feat(map): add geoid to decision map pins via event_meeting_jurisdiction (#1158)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: b2feee4de9f8feeb918dff00fea76ff9a0108694
verdict: approve-with-nits
---

# PR Review: feat(map): add geoid to decision map pins via event_meeting_jurisdiction (#1158)

## Summary
Adds the small contracted lookup mart `public.event_meeting_jurisdiction` (PK `event_meeting_id`, FK to `event_meeting` and `jurisdictions`, exact source precedence `event_meeting_document` -> `int_recorded_meeting` -> `event_youtube_with_jurisdiction`, no name matching) without altering `protected_after_drop` append-only parents. Wires it through ODCS/ODPS contracts, `publish_public_serving.sql`, `sync_public_to_neon.py`, `api/routes/decisions.py` (`geoid`), `api.types.ts` (`+2` lines), `decisionPopup.ts` (`/^(\d{5}|\d{7})$/` validation, reusing `MAP_POPUP_OPTIONS`), `DecisionsMapPage.tsx` (`"Open meetings →"` to `/jurisdiction/{geoid}/meetings`), and `web_docs/docs/development/site-map.md`. Notes `Heatmap.tsx` retired in `aac65a16b` (#4227). Live `hosting.dbt_guard` build passed (`PASS=26 WARN=0 ERROR=0`). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 13 (+436 / -9, excluding review file)
- Areas touched: dbt_project / packages/hosting / api / web_app / tests / web_docs
- Commits: `b2feee4de` feat(map): add geoid to decision map pins via event_meeting_jurisdiction (#1158); `800d07b90` merge `origin/main` (incl. PR #4691)

## CI Status (on `800d07b90`, before final review commit)
| Check | Status |
|---|---|
| Trusted author | Pass |
| PR conventions (`Write pull_requests/pr-N-review.md`, `linked issue`) | Pass |
| Detect Docker-relevant changes | Pass |
| Frontend Build (TypeScript + Vite) | Pass |
| Documentation Build (Docusaurus) | Pass |
| API Types (OpenAPI -> TypeScript) | Pass |
| CodeQL (actions, javascript-typescript, python) | Pass |
| Backend Tests (Python) | Must pass on final commit before merge |
| Docker Build Test (Full Stack) | Skipped |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (test stand-ins labeled `Testville, AL` / `dec_1`; coverage counts verified against live `public.event_meeting_jurisdiction`).
- **Personal data / Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean (neutral `"Open meetings →"` link).
- **Destructive or bulky data changes:** clean (`protected_after_drop` append-only `event_meeting` / `event_decision` untouched).

## Strengths
- Cleanly solves the `protected_after_drop` constraint with a `<1 MB` additive lookup mart.
- Exact source keys only (no name matching), deterministic `distinct on` / `array_agg` tiebreaks.
- All contract/serving/type layers synced (`event_meeting_jurisdiction.odcs.yaml`, `open-navigator-public-api.odps.yaml`, `publish_public_serving.sql`, `sync_public_to_neon.py`, `api.types.ts`).
- Strict 5- or 7-digit Census GEOID validation in `decisionPopup.ts` prevents dead links.
- Clean merge with `origin/main` (`800d07b90`, zero conflicts in `api.types.ts`, `API Types` green).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- Resolved: live `dev` build (`hosting.dbt_guard -- build --select event_meeting_jurisdiction`) passed after `@hammond-4669` rebuilt `int_recorded_meeting` (`PASS=26 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=26`, `7,209` rows in `18.18s`, `214` public views published, both enforced FKs verified).

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/marts/event_meeting_jurisdiction.sql`: `geoid` has a `not_null` constraint; `where j.geoid is not null` would harden against any future non-Census `jurisdictions` row (dbt `not_null` passed live with 0 nulls).
- `api/routes/decisions.py`: `LEFT JOIN event_meeting_jurisdiction` assumes the new table is published and synced to serving/Neon ahead of API rollout (wired in this PR).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1158-decision-map-geoid` (slug 18 chars <= 40); `Closes #1158`; Jira Attributes table (`MAP` / `MAP-5.1`); dated Contract note on #1158 |
| Conventional Commits | Yes | `feat(map): ...` |
| Keys & contracts | Yes | Enforced contract, PK `event_meeting_id`, FKs to `event_meeting` and `jurisdictions`, `accepted_values` |
| ODCS / ODPS & API types | Yes | `models.odcs --check` passed (213 contracts); `api.types.ts` `+2` lines |
| Serving & sync | Yes | Registered in `publish_public_serving.sql` (state filter + list) and `sync_public_to_neon.py` |
| Docs | Yes | Updates `web_docs/docs/development/site-map.md` |
| Tests | Yes | `pytest` 3/3, `vitest` 5/5, `ruff` clean, all 8 dbt tests passed live |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Live `hosting.dbt_guard -- build --select event_meeting_jurisdiction`: **`PASS=26 WARN=0 ERROR=0`** (`INSERT 0 7209 in 18.18s`; `int_recorded_meeting`: `6,609`, `event_meeting_document`: `420`, `event_youtube_with_jurisdiction`: `180`; `214` public views published; `325` enforced FKs verified).
- Live `public.event_meeting_jurisdiction` decision map coverage: **`2,009 / 2,201` pin rows (91.3%)**, **`941 / 958` distinct decisions (98.2%)**.
- `models.odcs --write && --check` (`213` contracts valid), `pytest tests/test_api_decision_map_geoid.py` (`3/3`), `vitest run src/lib/decisionPopup.test.ts` (`5/5`), `ruff` clean, `5/5` sample GEOIDs resolved via `PLACE_BY_ID_SQL`.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the final review commit.
