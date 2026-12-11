---
pr: 2912
branch: docs/2908-agile-navigator-design
title: "docs(development): agile_navigator, a private operations database for keys, data requests and donations"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: claude-code (/pr-review, replaces the 2026-12-09 automated heuristic review)
head_sha: f6e88b262e0296767593a7bb25268e5b60f6d9ad
verdict: approve-with-nits
---

# PR Review: docs(development): agile_navigator, a private operations database for keys, data requests and donations

## Summary

Docs only. It adds `web_docs/docs/development/agile-navigator.md` (the owner's 2026-12-09 decision, the tables, the
publish rule, the privacy rules, the admin pages and the build order) and `agile-navigator-credentials-plan.md` (the
part 1 build plan for #2909). Nothing is built, migrated or published by this PR.

## Scope of Change

- `web_docs/docs/development/agile-navigator.md` (new)
- `web_docs/docs/development/agile-navigator-credentials-plan.md` (new)
- `pull_requests/pr-2912-review.md`

## CI Status

All required checks pass on `f6e88b262`: Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions.
Docker Build Test skipped (no Docker files changed).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets: the automated blocker is a false positive.** The heuristic matched `postgres(ql)?://user:pass@…`. Every
  match in the diff is a placeholder: `u:p@h`, `x/…`, `lakebase.example`, or the local dev default
  `postgres:password@localhost:5433`, which `main` already carries in `.env.example`, `Makefile` and
  `.github/copilot-instructions.md`. Key-shaped strings in the plan are fakes (`AIzaFAKE`, `ghp_FAKE`) or built from
  parts in test code so scanners stay quiet. No real credential is in the diff.
- Fabricated data: none. The page requires raised totals summed from real `donation` rows and an explicit
  "nothing raised" state when there are none.
- Personal data: none in the diff. The design keeps donor names and emails out of `open_navigator`, the public API,
  logs and the site, and keeps anonymous donors anonymous.
- Destructive data changes: none.

## Strengths

- Every table has a primary key and foreign keys; money in cents (`bigint`), `date` vs `timestamptz` used correctly.
- Key values are never stored, and a test checks no value-like column exists; `notes` rejects key-like text.
- `agile.publish` refuses any target but `agile_navigator` and runs only on the owner's say-so, matching the standing
  "no prod publish without the owner" rule.
- Email to donors only with `email_opt_in`, with CAN-SPAM content (AGENTS.md "Contact").
- New Python goes in `packages/agile`, not `scripts/`; tables come from versioned migrations, not dbt, with the reason
  stated (records people enter, not transformed data).

## Findings

### 🔴 Blocking (Critical)

None. (The automated secret-pattern finding is a false positive; see Scans.)

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The secret heuristic will flag the same placeholders again on #2909's implementation PR. Using `u:p@h`-style
  placeholders everywhere (instead of `postgres:password@localhost`) would keep that PR's auto-review clean.

## Verdict

**approve-with-nits**
