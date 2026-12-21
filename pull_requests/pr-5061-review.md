---
pr: 5061
branch: fix/3355-northport-meetings-gap
title: "fix(ingestion): document Northport post-May bronze load (#3355)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: coordinator
head_sha: 62d4858754a57ba7efc8ba03b2db1dcd4cfe73b6
verdict: approve
---

# PR Review: fix(ingestion): document Northport post-May bronze load (#3355)

## Summary

Documents the #3355 investigation: City of Northport, AL kept loading captioned meetings after 2026-05-18 on channel
`UCJ-CNcKaCdmLsmUN1Hhk_6Q`; the May cutoff the owner saw was `topic_transcript_link` / keyword-scan lag. Adds a dbt
singular regression and a development page, with a cross-link from the nightly rebuild guard.

## Scope of Change

- `dbt_project/tests/assert_northport_captioned_after_may_3355.sql`
- `web_docs/docs/development/nightly-rebuild-guard.md`
- `web_docs/docs/development/northport-meetings-after-may-3355.md`

## Scans

| Scan | Result |
|---|---|
| Secrets | Pass — no credentials or env values in the diff |
| Fabricated data in a served path | Pass — warehouse counts are from a dated local check; no API/UI numbers invented |
| Personal data | Pass — government meeting metadata only |
| Nonprofit / neutral | Pass — informational investigation |
| Destructive / bulky data | Pass — docs + singular test only; no warehouse DROP |

## Findings

None blocking.

## Verification

- `dbt test --select assert_northport_captioned_after_may_3355` — PASS on local warehouse (2026-12-21)
- Docs kebab-case under `web_docs/docs/development/` with frontmatter
- Branch `fix/3355-northport-meetings-gap`; PR says `Closes #3355`; issue Done-when met by cause write-up, bronze+caption confirmation, and AL peer list

## Verdict

`approve`
