---
title: Local news every night
description: How town pages get new local news each morning, from the papers' own feeds and the Internet Archive, and the free word rule that decides which headlines are local government news.
sidebar_label: Local news every night
---

# Local news every night

Issue: [#5673](https://github.com/getcommunityone/open-navigator/issues/5673).

A town's news stopped on December 18 because nothing read news on a schedule. Now one job reads it every night.

## What runs

| When | What | Where |
|---|---|---|
| 11:17 p.m. Central | The Internet Archive's saved homepages of the 13 sites matched to a place, last 5 days | GitHub Actions (`ia-local-news-wayback.yml`) |
| 4:00 a.m. Central | `news-nightly`: the papers' own feeds, then the Archive's result, then the town pages | Here (`packages/hosting/systemd/`) |

The job is `python -m hosting.news_nightly` (`--dry-run` prints its steps and runs nothing):

1. **Feeds.** `python -m ingestion.news.outlet_feeds` reads the switched-on RSS and Atom rows of
   `dbt_project/seeds/local_news_feeds.csv` into `bronze.bronze_news_item` (`source = 'outlet_rss'`). A `{term}` row
   is a data center search, not the outlet's news, so it is not read. `--dry-run` reads and counts, and writes nothing.
2. **Internet Archive.** It downloads the newest finished scheduled run with `gh run download` into
   `data/cache/ia_local_news/nightly/<run-id>/` and loads it. No `gh`, no run or no result is noted on the run's line
   and in the daily brief; the feeds' news still goes out.
3. **Town pages.** `dbt build` of `int_ia_local_news_site__place`, `stg_news_item__place_pick`, `news_item`, `news_item_jurisdiction`,
   `news_story`, `place_local_news` and `place_local_news_check`, through `hosting.dbt_guard`. It waits up to an hour
   for another build, then skips the night. It never publishes to Neon or Lakebase.
4. The local API drops its cached answers.

Each run adds one line to `data/cache/news_nightly/runs.jsonl`. A failed step sends a phone alert with the step name
and time. The [daily brief](../development/job-alerts.md) says when the job last ran and how many headlines it added,
and asks for help when there has been no good run for 26 hours.

## Politeness and what we keep

Every request names `open-navigator`, reads the host's `robots.txt` first and goes one at a time, at least 3 seconds
apart for one host. A 403, a 429 or a bot check stops that host for the rest of the run, and nothing is retried. We
keep each headline, its link and its date. No summary, article text or byline is kept from a feed, and no article page
is opened.

A first read on December 30 (`--dry-run`): 36 of 36 feeds answered with 1,838 headlines in 128 seconds.

## Which headlines a town page shows

`place_local_news` shows a headline when its site serves one city or town
([how sites are matched](./internet-archive-local-news.md#how-a-site-is-matched-to-its-place-int_ia_local_news_site__place)),
it reports a local government acting, and it passes the private-name gate (`news_gate`) and the content-safety words
(`not_for_a_general_audience_regex`). The API runs the name gate again. A feed story has no saved copy at the
Internet Archive.

**The county's stories too** ([#5937](https://github.com/getcommunityone/open-navigator/issues/5937), 31 December 2026).
A story about the county government is filed under the county. A town's front page and Local News tab ask for
`GET /api/news?jurisdiction_id=…&include_county=true`, so they show it as well, newest first with the town's own and marked
with the county's name (`county_name`). The county comes from `jurisdiction_county`. A headline held for both shows once,
as the town's. A county's own page, and a request without `include_county`, hold that government alone.

A feed reaches a town page only when its outlet has a home place (`home_jurisdiction_id` in
`dbt_project/seeds/news_outlet.csv`, or an Internet Archive site match). On December 30 two switched-on feeds
have one: the Tuscaloosa Thread's, and Village Living's for Mountain Brook, AL (#5796). The other feeds' headlines stay in bronze.

"Reports a local government acting" is Jev's answer when there is one. Jev is a paid model past its monthly limit, so a
new headline has no answer, and a free word rule decides (`dbt_project/macros/local_government_headline.sql`). It takes
a headline that names a council, commission, board, ordinance, zoning or public hearing and what was done, and leaves
out sport, clubs, state boards, university boards, commentary and news about the members themselves.

### Roads, shelters and other public services

A second free word rule (`dbt_project/macros/local_public_service_headline.sql`, #5823) takes headlines about public
works and services when Jev has no answer: a bridge replacement starting, a road or sewer repair, a county opening a warm
shelter, an animal shelter reopening. The first rule missed these, because no council or board is named. On the
Tuscaloosa Thread's 35 headlines of December 21 to 29 it adds three: the Woolsey Finnell Bridge replacement, the
county's warm shelter and the Metro Animal Shelter reopening.

Jev was asked only whether a local government is acting, so its answers can't grade this rule. On December 30, 2026 we
read the 66 headlines it adds on the half of Jev's 98,063 not used to write it. Four were a charity's or a state agency's
work; words for charities were then added to what it leaves out.

### How well the rule agrees with Jev

Measured on December 30, 2026 against the 98,063 headlines Jev had answered. **Precision** is the share of the rule's
picks Jev also said yes to. **Recall** is the share of Jev's yeses the rule picks.

| Headlines | Count | Precision | Recall |
|---|---|---|---|
| All | 98,063 | 0.906 | 0.348 |
| Half not used to write the rule | 49,204 | 0.896 | 0.332 |
| Local news sites (`ia_local_news`) | 80,270 | 0.890 | 0.344 |
| GDELT | 17,793 | 0.945 | 0.359 |

The rule is strict on purpose: a football story shown as government news is worse than a missed one. It misses about
two in three of the headlines Jev would take. On the Tuscaloosa Thread's 35 headlines of December 21 to 29 it alone took
none: they were sport, weather, fires, holidays and state news.

To measure it again (read-only):

```bash
cd dbt_project
dbt compile --select local_government_headline_match
psql "$LOCAL_DATABASE_URL" -f target/compiled/open_navigator_dbt/analyses/local_government_headline_match.sql
```

A change to the rule should be judged on headlines not used to write it.

## Add one story or video to one town

Some news about a town comes from an outlet that isn't the town's own, such as a TV station. A person can add it, one
link at a time (#5796):

```bash
python -m ingestion.news.add_place_story --jurisdiction-id mountain_brook_0151696 \\
  --url "https://www.youtube.com/watch?v=iiHbWNFFQmI" --publisher "CBS 42"          # shows it, saves nothing
python -m ingestion.news.add_place_story ... --apply                                # saves it
```

- The headline, publisher and date are read from the page. A page that doesn't say its headline or date is refused.
  `--publisher` only replaces the name shown.
- A YouTube link is asked only through the VPN guard. Any other page's `robots.txt` is read first. A 403, a 429 or a bot
  check means stop.
- It lands in `bronze.bronze_news_item` with `source = 'place_pick'`, and shows after the next build of
  `stg_news_item__place_pick`, `news_item` and `place_local_news` (or the next night), with `site_key = 'place_pick'`.
- The government word rule isn't asked, because a person chose the story. The private-name gate and the content-safety
  words are, so a story can still be left out.
- It shows for a year with its date. Other local news shows for 28 days.

Its first use is why Mountain Brook, AL has no meeting recordings after January 2026: CBS 42's video "City of Mountain
Brook to stop streaming public meetings" (January 30, 2026).

## "News last checked"

`place_local_news_check` holds, for each place, the newest read of any of its news sites: the last feed read that
listed a story, or the last Internet Archive read that answered. `GET /api/news?jurisdiction_id=…` returns it as
`checked_at`, and the town's Local News tab and news block show "News last checked" with the day. It is null where the
time is unknown.

## Things to know

- **A newly matched site** must be added to `NIGHTLY_SITES` in the workflow to be read at the Internet Archive each
  night.
- **A by-hand full read** (two to three days) shares the workflow's one-at-a-time group, so the nightly Archive read
  waits behind it and GitHub cancels the ones that pile up. The feeds are still read every night.
- **Turn it off** with `systemctl --user disable --now news-nightly.timer`.
