---
pr: 4458
branch: cursor/fix-3788-alicia-channel-gate-c8ad
title: "fix(scrapers): document Alicia/Benson wrong-channel gate for #3788"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: coordinator (cursor cloud overnight)
verdict: approve
---

# PR Review: fix(scrapers): document Alicia/Benson wrong-channel gate for #3788

## Summary
Follow-up to #3803 for #3788. The transcript job already skips gated channels; this PR does not
change that path. It adds offline fixtures for the Alicia AR and Benson AZ channel ids resolved
from the issue's sample videos, expands the gate tests so they pin the dbt rule and the
unscored-vs-gated behaviour, and documents owner warehouse SQL to seed `manual_seed` verdicts
without deleting bronze. Verdict: approve. Warehouse writes remain for the owner.

## Scope of Change
- Files changed: 3 (+231 / -4) plus this review
- Areas touched: packages (scrapers tests/fixtures), web_docs
- Commits: cfb8c5827 fix(scrapers): document Alicia/Benson wrong-channel gate for #3788
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at review time; subscribed |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (docs/tests only; channel ids and video ids are real evidence from YouTube oEmbed).
- Personal data / privacy: clean. Channel handles and public video titles only; no private-person enrichment.
- Destructive data changes: clean. Explicit "do not delete bronze"; SQL is INSERT/UPSERT of classification verdicts and read-only checks. Gold purge is documented as an existing owner command, not run here.
- Nonprofit / neutral: N/A (pipeline gate docs).

## Strengths
- Reuses the existing gate (`is_junk` / `is_government`) and seed-preservation contract; no new public names.
- Fixture + doc stay in sync via a test that requires both channel ids in the markdown.
- Clear `Refs` (not `Closes`): remaining Done-when lines need the local warehouse.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- The fixture load uses `importlib` because `tests/fixtures` is not a package; fine and matches other
  fixture patterns that use `Path`, just a little heavier. Not worth changing in this PR.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Refs #3788; branch `cursor/fix-3788-…-c8ad` |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| New Python in packages/ | yes | tests/fixtures only; nothing in `scripts/` |
| Docs under web_docs | yes | governed gate page updated |
| Tests for behaviour | yes | 9 offline tests; gate already on main via #3803 |
| No bronze delete | yes | documented and scanned |

## Test Coverage
- Run: `pytest packages/scrapers/tests/test_backfill_transcripts_channel_gate_3788.py` → 9 passed.
- `ruff check` on changed Python → clean.
- Not run: warehouse SQL against `localhost:5433` (port closed in this environment).

## Verdict
approve — docs and fixtures correctly advance the offline slice; merge when required CI is green.
Owner still applies the seed verdicts and count/served checks on #3788.
