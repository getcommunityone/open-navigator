---
pr: 5327
issue: 5293
branch: fix/5293-civicclerk-cancelled-meetings
title: "fix(events): carry CivicClerk cancellations and exclude them from marts"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: claude-cli (cross-model review)
verdict: approve-with-nits
---

# PR Review: fix(events): carry CivicClerk cancellations and exclude them from marts

## Summary
CivicClerk cancellations were being dropped on the floor. The scraper now writes `raw.isCanceled`, derived from a flag,
status, title or notice. `stg_bronze_platform_meeting` exposes `is_canceled`, and `upcoming_meeting` and
`place_platform_meeting` filter on it. They also filter on a `cancell?ed` title regex, and the agenda and livestream
legs of `upcoming_meeting` get the same title filter. The SQL is valid. I traced the two joins and they preserve grain
and the enforced contracts. The `raw` access is NULL-safe. I found no secrets, PII, fabricated data or destructive
changes. The remaining issues are about false positives and coverage gaps, not correctness blockers. Verdict:
approve-with-nits, with two items I'd fix in this PR or file as `action-item` issues.

## Scope of Change
- Files changed: 6 (+105 / -1)
- Areas touched: dbt_project (staging and 2 marts), packages/scrapers, web_docs
- Commits: `5107fffbc fix(events): carry CivicClerk cancellations and exclude them from marts`
- Range reviewed: `origin/main...HEAD`

## Rubric
| Rule | Result |
|---|---|
| Issue first | Branch `fix/5293-civicclerk-cancelled-meetings` follows `<type>/<issue>-<slug>`. I couldn't check the PR body for `Closes #5293` or the issue's four parts from here. |
| Conventional Commits | Pass. The commit carries a `fix(events):` subject. I couldn't confirm the co-author trailer from the log output I read. |
| No fabricated data | Pass. No numbers are introduced; cancelled rows are removed, not replaced. |
| New Python in `packages/` | Pass. The change is in `packages/scrapers`, nothing in `scripts/`. |
| dbt for transformations | Pass. The JSONB extraction (`raw->>'isCanceled'`) is in a dbt staging model. The Python only writes a flag into `raw`, which is scraper-side normalisation. |
| Naming | Pass. No `dim_`/`fact_` names. |
| Keys / contracts | Pass. The contracts are unchanged, and the reasoning is under "Grain and contract checks" below. |
| Docs | Pass. `upcoming-meetings.md` is updated in the same PR. |
| Tests | Partial. The scraper tests are real, but the dbt side is only source-text greps (see Findings). |
| Shared libraries | I couldn't confirm that the `packages/scrapers` tests ran. I did not run them: they are the touched package's own tests and CI runs them (AGENTS.md: no whole suites locally). |

Scans:
- **Secrets:** clean.
- **Fabricated data:** clean.
- **Personal data:** clean. Only meeting titles and a boolean flag are added.
- **Destructive changes:** clean. Only SELECT/WHERE logic changes, with no table drops or data deletion.
- **Neutrality and content safety:** not touched. The change removes rows and adds no user-facing words.

## Grain and contract checks (the specific questions asked)
1. **Does the join preserve grain?** Yes.
   - `stg_bronze_platform_meeting.platform_meeting_id` is `md5(platform|meeting_uid)` over the bronze PK, so it is unique per row. `_schema_stg_platform_meetings.yml` tests it `unique` and `not_null`.
   - `platform_meeting` is a 1:1 projection of that staging model (left-joined to `jurisdictions`), so its `platform_meeting_id` is unique too.
   - The new `LEFT JOIN ... ON s.platform_meeting_id = p.platform_meeting_id` is therefore many-to-one at most. It cannot fan out rows in `upcoming_meeting.platform_rows` or `place_platform_meeting.platform`.
   - The join is a LEFT join with `coalesce(s.is_canceled, false)`, so an unmatched row is kept rather than dropped.
2. **Enforced contracts?** Preserved.
   - Both marts have `contract.enforced: true`. The select lists are unchanged, so the columns and types are identical.
   - The new column is added only to the staging view, which carries no enforced contract. I did not run `dbt ls` or a build.
   - The `public` primary and foreign keys declared in the schema yml files are untouched.
3. **Is `\m(cancell?ed)\M` valid in Postgres?** Yes.
   - `\m` and `\M` are start-of-word and end-of-word anchors in Postgres Advanced Regular Expressions.
   - `cancell?ed` matches both `canceled` and `cancelled`.
   - The same file already uses `\mboc\M`.
   - With `standard_conforming_strings` on (the default), the backslashes in a plain SQL literal are not escapes.
   - dbt/Jinja leaves them alone.
   - `~*` and `!~*` are case-insensitive. The staging model also uses the positive `~*`, which is valid.
   - I could not run it against the warehouse in this session (the psql call was blocked), so this rests on the documented Postgres semantics plus the existing use of `\mboc\M`.
4. **Is `raw->>'isCanceled'` safe if `raw` is NULL or malformed?** Yes.
   - The bronze column `raw` is `jsonb` (`store.py:55`), so it cannot hold malformed JSON.
   - `NULL->>'x'` is NULL, and it becomes `''` through the inner `coalesce`.
   - A non-object value (array or scalar) makes `->>` return NULL with no error.
   - `jsonb true` renders as `'true'`, which the `in ('true','t','1')` test accepts.
   - The expression is NULL-safe end to end. The outer `coalesce(..., false)` is redundant because the `case` can never return NULL.
5. **Secrets, PII, fabricated data, destructive?** None.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
1. **The title regex drops live meetings whose title merely mentions a cancelled one.**
   (`upcoming_meeting.sql` platform, agenda and livestream legs; `place_platform_meeting.sql`; staging `is_canceled`.)
   - `\m(cancell?ed)\M` matches anywhere in the title, not only a status marker.
   - Titles like "Special Meeting (replaces cancelled Dec 10 meeting)", "Rescheduled – previously cancelled", or "Hearing on the canceled ordinance" would be excluded though they are real meetings.
   - The livestream leg is the riskiest, since a YouTube title is free text.
   - Consider anchoring it to a marker form (leading "CANCELLED -", trailing "– CANCELLED", "(Cancelled)") or documenting the trade-off in `upcoming-meetings.md`.
   - Because the rule now lives in four SQL places plus the Python regex, move it to a macro next to `meeting_title_regex()`. That is the same pattern the repo already uses.
2. **`eventNotice` is a broad signal in the scraper.**
   (`public_portals.py`, `_civicclerk_is_canceled`.)
   - A notice field that says "This meeting may be canceled due to weather" or "…if canceled, residents will be notified" marks a held meeting cancelled.
   - Because it sets `raw.isCanceled`, the meeting is then suppressed from both marts.
   - Restrict the notice check to the leading words, or drop it unless real CivicClerk payloads show it carrying the cancellation.
   - The PR doesn't cite a real payload for `status`, `eventStatus` or `eventNotice`, so those field names are unverified.
   - Also, `event.get("isCanceled")` is truthy for the string `"false"`. Use an explicit `is True` or string parse.

### 🔵 Nits
1. `stg_bronze_platform_meeting` has a new `is_canceled` column that isn't described in `_schema_stg_platform_meetings.yml`. Add a description and a `not_null` test. The expression can never be NULL, so the `not_null` test would pass.
2. The inner `coalesce(case ... end, false)` is redundant and the SQL could be simplified.
3. Coverage gaps remain. `meeting_source_map.sql` and `platform_meeting` still carry cancelled meetings. Rows already in bronze get the flag only when re-scraped, until then only the title regex applies. State this in the docs, and open an `action-item` if the other readers (Legistar and others) also expose cancellation.
4. The doc line "Past platform events with no agenda, minutes, or video remain excluded" describes existing behaviour. It's fine, but it is not part of this fix.

## Tests
- `test_civicclerk_carries_cancellation_flag_into_raw` (8 parametrised cases) is a good regression test for the scraper. It fails before the change because `raw` never carried `isCanceled`.
- It doesn't cover a false positive (for example "may be canceled"), nor a `status` of "Active".
- `test_dbt_models_exclude_cancelled_and_empty_past_meetings` only greps the SQL text for substrings. It would still pass if the filter were wrong or sat in a dead branch, so it is a smoke test, not behavioural proof.
- Add either a dbt unit test or data test, or a small fixture run, with one cancelled and one live row, to show the filter excludes only the cancelled one. If that isn't possible here, the docs should say it is untested.
- I did not run any tests locally, per the repository's rule on whole-suite runs. I did not run `dbt ls --select stg_bronze_platform_meeting+` either. I recommend running it before merge to confirm the downstream set (`meeting_source_map`, `event_documents`, `platform_meeting` and others) is unaffected. CI status on the head commit is not checked here.

## Verdict
**approve-with-nits.** The joins keep grain and contracts, the regex is valid, and `raw` handling is NULL-safe. Nothing blocks merge, subject to CI being green. I'd address findings 1 and 2, or file them as `action-item` issues, before this is relied on for suppressing real meetings.

## Follow-up applied
- Tightened `_civicclerk_is_canceled` to parse boolean/string flags explicitly (`"false"` is no longer truthy) and match `eventNotice` only when anchored at the start of the notice.
- Added negative regression tests for `"Meeting may be canceled due to weather."`, `isCanceled: "false"`, and `status: "Active"`.
