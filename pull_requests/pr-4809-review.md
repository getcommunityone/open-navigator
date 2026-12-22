---
pr: 4809
branch: feat/4768-partners-page
title: "feat(partners): add /partners page and partner_api_key endpoint"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(partners): add /partners page and partner_api_key endpoint

## Summary
Adds the footer-only `/partners` page (`web_app/src/pages/PartnersPage.tsx`, route, footer link, sitemap entry, `AUTH_PATH_PREFIXES`, `HUBS`, `site-map.md`, Vitest/unit tests), the app-owned `partner_api_key` model (`api/models.py`, `api/data_version.py`, `sync_public_to_neon.py`, `119_revoke_public_reader_runtime_tables.sql`), `POST /api/partners/api-key` (`api/routes/partners.py`, `api/main.py`, pytest), and regenerated `api.types.ts` (including pre-existing `#4753` drift). Leaves the `/research` -> `/partners` link open under `#4768` until `#4762` lands.

## Scans
- **Secrets / Security:** Clean. Uses `require_auth`, `c1p_` + `secrets.token_urlsafe(32)`, reuses `obituary_partners.hash_api_key` (SHA-256), never stores or logs raw keys, and revokes `public_reader` access via `119_revoke_public_reader_runtime_tables.sql` plus `RUNTIME_OWNED` / `RUNTIME_WRITTEN_TABLES`.
- **Nonprofit neutrality & `AGENTS.md`:** Clean. Shows `NEUTRAL_LINE` verbatim (`data-neutral-line=""`), states a partnership is not an endorsement, and uses identical equal-offer wording for every local official and legislature. Footer-only link.
- **Fabricated data / Privacy / Destructive changes / Owner gates:** Clean. Purely additive app-owned table and route; no live DB mutation or deploy.
- **Conventions & sync:** Clean. Branch `feat/4768-partners-page` (slug 13 chars), `Refs #4768`, Jira Attributes table (`CIV` / `CIV-3.2` / `SCRUM-2830` / `SCRUM-1592`), `jcbowyer` (`Trusted author` passed), docs updated in `site-map.md`, no overlap with open PRs `#4761`/`#4763`/`#4806`/`#4807`/`#4808`.

## Verification
- Full diff, issue #4768, `hash_api_key` definition, migration `119` header, and open PR list inspected directly.
- Author reported: partners API test suite (7 passed), `test_seo.py` + `test_brand_name.py` (83 passed), `test_api_reports_4284.py` (25 passed), `ruff` clean on touched lines.
- CI (`Frontend Build (TypeScript + Vite)`, `API Types`, `Backend Tests`, `CodeQL`) must pass green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `api/routes/partners.py:51-74`: No per-user key cap or revocation endpoint yet; file a follow-up before `c1p_` keys gate elevated quotas or partner-only scopes.
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`: Re-run the idempotent migration on any Neon dev/local DB once `partner_api_key` is created.
- Sequential rebase note: `#3354` also plans additive edits to `sync_public_to_neon.py` and `api.types.ts` (already coordinated in #180).
