---
pr: 3888
issue: 1939
verdict: approve
---

# PR #3888 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/1939-story-preview-city`, `Refs #1939` (one slice); the issue has all four parts.
- **Scans:** no secrets, no fabricated text (the title names only the URL's own scope, as the page's scope label does), no personal data.
- **UX rule (web_app/CLAUDE.md, scope label matches the filter):** the preview names exactly the `?city=` + state the page is filtered to; no city is named without a state.
- **Security:** the city is matched against a strict place-name pattern before use and the tags are still HTML-escaped (`_attr`); an injected value falls back to the state title. City links are noindex, so unverified names never reach a search index. nginx already skips caching shells with such a query.
- **Correctness:**
  - Canonical and breadcrumbs stay the state's (or the story's when the state is thin); only `og:url`/`twitter:url` take the city link.
  - Server `city_label` and client `cityLabel` use the same pattern; tests pin the same strings on both sides.
- **Verification:** `tests/test_seo.py` 71 passed; `routeMeta.test.ts` 20 passed; `tsc` clean.
- **Docs:** `story-link-previews.md` records the decision and what remains.

No blocking findings.
