---
pr: 4209
issue: 4208
title: "docs(web_docs): add the proposed site map to the docs"
verdict: approve
head_note: supersedes the automatic review of a0d0ce895, which found nothing
reviewed: 2026-12-16
---

# Review of PR #4209

Self-review by the authoring agent.

## Summary
Adds `/docs/development/site-map`, the proposed site map with every page, section, filter and drill-down marked as on the
site, partly there or new, and links it from the sidebar and two related pages.

## Blocking
None.

## Rule checks
- Fabricated data: clean. The counts are totals of the list on the page. Statuses were read from the code, and the page says each page was not clicked through.
- Personal data: clean. No people are named.
- Private operations records: clean. Admin tools are listed by name only, as they already are in this public code.
- Docs rules: kebab-case file under `web_docs/docs/development/`, with frontmatter.

## Nits
- The page is a dated snapshot (December 16, 2026). It needs updating as the build order is worked through.

## Test coverage
Docs only. The Documentation Build check covers syntax and links.

## Verdict
approve. Merge once the required checks are green.
