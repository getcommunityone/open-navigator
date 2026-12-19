---
pr: 4710
issue: 2263
verdict: approve
---

# PR #4710 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `chore/2263-deflock-schedule`, `Closes #2263`; the issue has all four parts and a Jira line.
- **Scans:** no secrets, no fabricated data, no personal data, no data deletion. The nightly step selects two models by name with no `+`.
- **Correctness:** the loader's exit codes were read in `cameras.py`: 0 loads, 4 refuses a truncated file, 2 and 3 mean no file or a bad feed. Step 2d runs the dbt build only on exit 0 and never passes `--force`. The dbt build goes through `hosting.dbt_guard` like the other steps.
- **Docs:** `deflock-alpr-cameras.md` has the schedule section, as the issue asks.
- **Verification:** doc and runbook change only; nothing was run against the warehouse. CI builds the docs.
- **Agent rules:** `.claude/commands/nightly-crawl.md` is a runbook, not `AGENTS.md` or `CLAUDE.md`, so the wait-for-owner exception for rule changes does not apply.

No blocking findings.

## Nits
- The first nightly run after merge is where the `--select source:` freshness syntax gets proven. The issue itself names that command.
