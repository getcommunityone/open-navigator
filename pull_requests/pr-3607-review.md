# PR #3607 review — docs(volunteers): start-here guide and volunteer label on 6 issues

**Branch:** `docs/3033-volunteer-start-here`  
**Closes:** #3033  
**Reviewer:** frontend-specialist (automated, 2026-12-14)

---

## Scans

| Scan | Result |
|---|---|
| Secrets | ✅ No credentials, tokens, or env content in diff |
| Fabricated data in served path | ✅ Docs page only; no code, no served data |
| Personal data | ✅ No personal data touched |
| Privacy and data ethics | ✅ No personal records or scraping changes |
| Destructive data changes | ✅ No data deletions or large binary files |

## CI (at time of review)

CI is running. The diff is a single new Markdown file — only the **Documentation Build** check is exercised by this change. No Python or TypeScript code is modified.

## Compliance table

| Rule | Status |
|---|---|
| Issue first | ✅ Issue #3033 exists; has Problem, Done when, Contract, Read first |
| Branch naming | ✅ `docs/3033-volunteer-start-here` |
| Conventional Commits | ✅ `docs(volunteers): start-here guide and volunteer label on 6 issues (#3033)` |
| Closes #issue | ✅ PR body says `Closes #3033` |
| No fabricated data | ✅ No data in this PR |
| New Python in `packages/` | ✅ No Python added |
| dbt for transformations | ✅ No dbt changes |
| No `dim_`/`fact_` naming | ✅ No data model changes |
| Docs in `web_docs/docs/` | ✅ New file is `web_docs/docs/development/volunteer-start-here.md` |
| Docs kebab-case + frontmatter | ✅ Filename is kebab-case; file has YAML frontmatter with `sidebar_position` and `title` |

## Findings

None.

## Done-when checklist (from #3033)

- [x] `web_docs/docs/development/volunteer-start-here.md` covers setup (uv, local services, test-only database), `volunteer` label and how to pick an issue, cost/privacy rules, spot-check steps, and PR process.
- [x] At least six issues carry the `volunteer` label: #3031, #2996, #2968, #2990, #3032 (spot-check page), #3111 (Jev gate measurements).
- [ ] Docs build passes — pending CI.

## verdict: approve-with-nits

No blocking or should-fix findings. One nit: the "spot-check page" (#3032) and "Jev pre-screen" (#3111) are labelled correctly but their issue titles suggest they are complex ML tasks, not typical first-contribution volunteer work. Consider adding a note in the guide that `volunteer` issues vary in difficulty and linking to the `good first issue` label for the simplest tasks. Not blocking.
