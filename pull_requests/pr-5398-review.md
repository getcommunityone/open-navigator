---
pr: 5398
branch: feat/4762-research-catalogue-and-page
title: "feat(research): add research catalogue, /research page, and research-and-partners docs (#4762)"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: feat(research): add research catalogue, /research page, and research-and-partners docs (#4762)

## Summary
Rescues the complete `#4762` research catalogue implementation cleanly onto `origin/main` (`7929f9d0f`), excluding unrelated `grandkid_outlook` and `opportunity_atlas` edits that were sitting in the older local worktree, and completes the two remaining cross-links for `#4768` (`/research` links to `/partners`) and `#4770` (`research-and-partners.md` documents the built feedback loop).

- **Data & contracts:** 4 seeds (`research_*_seed.csv`), 4 marts (`research_work`, `research_author`, `research_work_author`, `research_work_use`), 4 ODCS contracts, ODPS output ports, `publish_public_serving.sql`, and `LAKEBASE_SERVING` in `sync_public_to_neon.py`.
- **API & types:** `api/routes/research.py` (`GET /api/research`, returns `{available: false, works: []}` cleanly before publishing), registered in `api/main.py`, with `web_app/src/lib/api.types.ts` regenerated (`+122/-0` lines).
- **UI:** footer-only "For researchers" link to `/research`, `Research.tsx` linking to `/partners` instead of `/chat`, `App.tsx`, `routes.json` (`sitemap: true`), and `pageClose.ts`.
- **Docs:** `web_docs/docs/development/research-and-partners.md` and pointer in `web_docs/docs/data-sources/citations.md`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. `Research.test.tsx` uses `renderToStaticMarkup`, so React emits harmless `useLayoutEffect` SSR warnings from React Router in stderr; all assertions pass deterministically.
2. `dbt compile` prints pre-existing `MissingArgumentsPropertyInGenericTestDeprecation` and view-constraint warnings unrelated to this PR.

## Verification
- `pytest -q tests/test_api_research.py tests/test_research_catalogue_4762.py tests/test_api_partners_4768.py tests/test_api_partner_feedback_4770.py` → `24 passed`.
- `ruff check api/routes/research.py tests/test_api_research.py tests/test_research_catalogue_4762.py` → `All checks passed!`.
- `dbt compile --profiles-dir ... --select research_work research_author research_work_author research_work_use` → exit `0`.
- `npx tsc --noEmit` → exit `0`.
- `npx vitest run src/pages/Research.test.tsx src/components/SiteFooter.test.tsx src/components/footerLinks.test.ts src/lib/pageClose.test.ts src/pages/PartnersPage.test.tsx src/components/PartnerFeedbackSection.test.tsx` → `6 passed (29 tests)`.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: clean (published author names only; `orcid` stays empty until verified; no personal emails; partner feedback never copies email/name to public issues).
- Fabricated data / nonprofit neutrality: clean (seed entries checked against registries; neutral wording throughout).

## Verdict
approve-with-nits.
