---
pr: 4853
branch: feat/3038-news-meeting-links
title: "feat(news): add gold.news_meeting_link article-to-meeting mart (#3038)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer (read-only swarm agent)
head_sha: c7faa4d4511c9414abf51bc1cfad123d2872cf80
verdict: approve-with-nits
---

# PR Review: feat(news): add gold.news_meeting_link article-to-meeting mart (#3038)

## Summary

Adds local (non-`serving`) contracted dbt mart `gold.news_meeting_link` (`news_meeting_link.sql` +105, `_schema_news_meeting_link.yml` +146, unit test `news_meeting_link_filters_dc_window_action_and_school_boards`) implementing the deterministic `place_topic_action_14d` article-to-meeting link rule, plus `web_docs/docs/development/news-meeting-linking.md` (+61) recording the 2026-12-10 GDELT probe decision and privacy boundaries. Refs #3038.

## Scans

- **Secrets / Fabricated data / Neutrality / Destructive changes / Owner gates:** Clean. Purely additive local gold mart; no `serving` tag; no article body text; neutral doc wording for future `"In the news"` badge.
- **Privacy and data ethics:** Clean. Headline, publisher, URL, and date only; zero private-person profiling (`V2Persons`/`Quotations` stay dropped); excludes DC and school boards (`NOT EXISTS` against `int_school_board_recording`).
- **Contract & conventions:** Clean. Verified `news_item.news_item_id` and `jurisdictions.jurisdiction_id` (`text`, PK) match FK types on `origin/main`; `topic_id` uses dbt `relationships` test; `contract: enforced: true`. Branch `feat/3038-news-meeting-links` (slug 18 chars), `Refs #3038`, Jira Attributes table (`SRC-7.1` / `SCRUM-1638` / `SCRUM-2060`), author `jcbowyer`, docs added in same PR, no overlap with open PRs `#4761`/`#4763`/`#4851`/`#4852`.

## Verification

- Full diff, FK column types on `origin/main`, issue #3038, and open PR list inspected directly.
- Unit test covers valid match, DC, no action, `named_in_title=false`, `>14d`, before meeting, and school board; deterministic `distinct on` tie-break (`n_keyword_hits desc nulls last, start_seconds asc nulls last`).
- Author reported: `cd dbt_project && dbt parse --quiet` OK and read-only `dev` dry-run (`12` rows, `9` stories, `7` meetings, `0` dups, `0` SB, `0` DC, `12/12` spot-checked).
- Live `dev` `hosting.dbt_guard` build waits on external `pid 560359`.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `dbt_project/models/marts/news_meeting_link.sql:50`: Use `(n.published_at at time zone 'UTC')::date` so `days_after_meeting` does not vary with Postgres session timezone.
- Run `hosting.dbt_guard -- build --select news_meeting_link` once `pid 560359` clears to verify contract DDL, FKs, and the dbt unit test live.
