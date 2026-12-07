---
pr: 2361
branch: feat/2317-place-meeting-mention
title: "feat(dbt): link meetings to the shelters and food pantries they name"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(dbt): link meetings to the shelters and food pantries they name

## Summary
This PR adds `place_meeting_mention`, which links each `homeless_resource` place to the meetings of its own city or
county that name it. Each link carries a `<mark>` excerpt. The match is deterministic (a gazetteer of our own names,
no LLM). The rules for a distinctive name, the nearby help word and the same jurisdiction were tuned on one sample,
then checked by hand on a fresh one: 49/50 right. Domestic violence locations are never linked. The mart is built in
gold and not published. Approve.

## Scope of Change
- 8 files: dbt staging, intermediate, mart, macro and schemas; a design note; a docs section.

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |

## Scans
- **Secrets:** clean.
- **Fabricated data:** clean. Every row quotes the transcript verbatim, with the matched name highlighted.
- **Personal data:** reviewed.
  - Excerpts are meeting speech, which can include speakers' own self-introductions ("my name is …").
  - The mart isn't served. When #2294 serves it, it must apply the "First L." rule for private speakers, the same
    as other served transcript excerpts.
  - Withheld (DV) places are never linked.
- **Destructive changes:** none.

## Strengths
- **Prefilter speed.** The bronze GIN prefilter uses single words. Phrase queries took over 5 minutes; single words
  take 2.5 s.
- **Government names.** Offices named after a government ("Hennepin County", "City of Atlanta") are excluded, so they
  can't link to every meeting there.
- **Honest precision.** The PR reports the tuning sample (40/50) and the fresh sample (49/50) separately.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- **Before serving, apply the private-speaker rule to the excerpts.** A self-introduction can name a resident. This
  belongs in the serving PR (#2294), not here.
### 🔵 Nits / suggestions (Minor)
- **One place dominates.** "Connections for the Homeless" (Evanston) is a large share of rows. A per-place cap when
  serving would keep one place from crowding out the rest.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2317 |
| dbt for transformations | ✅ | |
| Keys | ✅ | PK `place_meeting_mention_id`, uniqueness test, tested FKs |
| Match evidence | ✅ | `excerpt_html` is never null and carries `<mark>` |
| Decision written down | ✅ | `place-meeting-mention-design.md` |
| No paid compute | ✅ | |

## Verdict
approve
