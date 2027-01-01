---
pr: 6023
branch: claude/lucid-rubin-9wopzc
title: "feat(place): show why land-use requests get approved or denied"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: read-only reviewer subagent and coordinator
verdict: approve-with-nits
---

# PR Review: feat(place): show why land-use requests get approved or denied

## Summary

Adds the main arguments against Tuscaloosa's land-use requests to its Meetings page, with two marts, an endpoint and a docs page.
The reviewer ran the SQL on public Tuscaloosa decisions and found no blocking problem and three to fix. All three are fixed on
the branch. The full dbt project has not been run: no warehouse was reachable.

## Scope of Change

- Areas touched: api / web_app / web_docs / dbt_project / packages (hosting)
- Range reviewed: `origin/main...c3dcdad`, then the fixes by the coordinator

## CI Status

See the PR checks. `PR conventions` fails on the branch name only: this cloud session was given `claude/lucid-rubin-9wopzc`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets, fabricated data, destructive changes: clean.
- Personal data: clean. The objection text stays in the intermediate model; headlines are redacted by the API.

## Strengths

- Each count says what it is out of, and the number of approvals with no objection on record is shown.

## Findings

### Blocking

None.

### Should fix (all fixed)

1. Commission votes recorded as "Recommended for approval" were dropped while recommended denials counted. The outcome rule is now the
   macro `land_use_request_outcome`, with examples as a test. Tuscaloosa went from 127 to 133 approvals.
2. The SQL rules had no tests. Added outcome examples, pattern examples and the 63 hand-labelled requests.
3. The docs didn't say that both tables are held back from the public site. They do now; publishing is the owner's call.

### Nits

- Fixed: bare "driveway" and "covered parking" no longer count as traffic or parking.
- Fixed: arguments past the first five are behind "Show more"; they were hidden.
- Fixed: the endpoint has an OpenTelemetry span.
- Open: the heading says "why", while the list holds arguments against only. The ⓘ says the counts don't show what caused a result.

## Verdict

**approve-with-nits**
