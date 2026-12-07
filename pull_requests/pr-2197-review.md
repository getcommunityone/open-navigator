---
pr: 2197
branch: feat/2192-seo-brand-term
title: "feat(seo): own a distinct brand search term and link the main sections site-wide"
author: johnbowyer
reviewed_at: 2026-12-06
reviewer: general-purpose subagent (Sonnet, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(seo): own a distinct brand search term and link the main sections site-wide

## Summary
The home page's `<title>`, `og:title`, `twitter:title` and server-rendered `<h1>` now carry "CommunityOne Open Navigator", a search term no other "CommunityOne" holds. The Organization and WebSite JSON-LD add it as an `alternateName` and get a `disambiguatingDescription`. A footer nav links the eight main sitemap sections on every page. The docs record the decision and give the owner an off-site checklist (Wikidata, Candid, directories, backlinks). Tests and builds pass. One nit (config drift) was fixed during the review. The other two are wording or design notes, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 10 (+169 / -22, excluding the review file)
- Areas touched: api, web_app, web_docs, tests
- Commits:
  - 091210bb feat(seo): own a distinct brand search term and link the main sections site-wide
  - 328858bc merge of origin/main
  - 86fcfe2a docs(pr-2197): auto-write rubric review [skip review]
  - plus the review commit: fix(seo): keep routes.json alternateName in step with the JSON-LD
- Range reviewed: `b1cbc8ff..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pass |
| CodeQL | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. A grep of the diff for keys, tokens, passwords and private keys found nothing, and the pre-commit secret hooks passed.
- **Fabricated data:** clean. There are no numbers in served code. The title's 56-character count is about the copy, not data.
- **Personal data / privacy:** clean. The only identifiers are the organization's existing public EIN and city, which were already in the JSON-LD. No private person appears, and there's no CareQuest reference.
- **Destructive data changes:** clean. No data, `data/cache/` or warehouse change.

## Strengths
- The Organization `name` stays exactly `CommunityOne`, which the test enforces, so existing brand signals aren't thrown away.
- `footerLinks.test.ts` ties every footer link to a public `routes.json` sitemap route, so the footer can't link a private or dead page.
- The home `<h1>` comes from config (`site.homeHeading`) through the existing `RouteMeta.heading` path, so no special-casing elsewhere.
- The decision page lists the rejected options and how success will be measured in Search Console.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. **Fixed in review.** `web_app/src/data/seo/routes.json:4`: `site.alternateName` was still the string `"Open Navigator"` while the JSON-LD carried an array. It was verified by grep that nothing reads it, so this was drift rather than a bug. It is now the same array, and `tests/test_seo.py` asserts that the JSON-LD equals `seo.SITE["alternateName"]`.
2. `web_docs/docs/development/seo-brand-disambiguation.md`: "under Google's cutoff". Google truncates by pixel width. 60 characters is a heuristic, so the claim is approximately true. No change needed.
3. The footer Explore row repeats the header's Data stories and Search links. That's deliberate: the row is a site-wide plain-link list for crawlers, and it wraps with `flexWrap`. Mobile layout wasn't checked in a browser.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2192 has all four parts; branch `feat/2192-seo-brand-term`; body says `Closes #2192` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | Only `api/seo.py` constant + property |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label / match evidence | n/a | No filtered surface |
| Docs | Yes | Governed page updated; decision page under `development/`, kebab-case, frontmatter |
| Telemetry and logging | n/a | |
| Tests | Yes | New home title/heading test; JSON-LD test extended; footer link test |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage
Tested:
- the home `<title>` in `index.html` matches `site.defaultTitle`, which is at most 60 characters;
- the server-rendered home `<h1>`;
- `alternateName` and `disambiguatingDescription` on both JSON-LD nodes;
- every footer link is a unique public sitemap route.

Run locally:
- `pytest tests/test_seo.py`: 27 passed;
- `vitest` on footerLinks, routeMeta and useDocumentTitle: 21 passed;
- `npx tsc --noEmit`: clean;
- `npm run build` in web_app and web_docs: both OK;
- `ruff check`: clean.

Not tested: the footer's look in a browser.

## Verdict
**approve-with-nits.** Nothing blocks. Nit 1 is fixed on the branch. Merge once Backend Tests and API Types are green.
