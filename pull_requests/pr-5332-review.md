---
pr: 5332
verdict: approve-with-nits
reviewed_at: 2026-12-25
reviewer: claude-cli
---

# PR #5332 review: read recorded platform links before YouTube search (#5154)

Branch `feat/5154-read-platform-links-before-search`, one commit, `ada0688f2`. It changes 5 files: `scrapers/meeting_pages/find.py`, `scrapers/youtube/load_missing_county_channels.py`, a test file and two docs pages.

## Summary

Discover's website-read phase already records platform links (Granicus, Legistar and the rest) in `bronze.bronze_meeting_page_found`. This PR adds three things:

1. After a size band's website passes finish, it reads the collected links with the existing `platforms.run.read_targets` and writes to `bronze.bronze_platform_meeting`.
2. In the search pass, it skips a place whose platform already has meetings on 2 or more distinct dates in the last 30 days.
3. It adds the helpers `platform_targets_from_links` and `read_discovered_platform_links`.

The design is sound. It reuses the polite platform reader instead of adding a new fetcher, and everything is in `packages/`. No blocking findings.

## Scans

| Scan | Result |
|---|---|
| Secrets | None. |
| Fabricated data | None. No served path is touched. |
| Personal data | None. The data is government platform URLs and meeting dates. |
| Privacy and neutrality | Not applicable. No served text, and no person-level data. |
| Destructive or bulky | None. |
| Scraping politeness | Passes (details below). |

Scraping politeness, from reading the code:
- `read_targets` groups portals by host. One worker reads each host's portals in sequence.
- `PoliteClient` enforces a per-host interval and stops a host that answers 403, 429 or a bot check (`platforms/http.py`, `read_targets` docstring).
- The platforms named in `AGENTS.md` are covered by the public-meeting-platform exception.
- The `concurrency=8` is across hosts, not within one host.

## Checks

I did not run CI, pytest, ruff or `tsc`. This review is from reading the diff and the code it calls. The `AGENTS.md` rule that GitHub runs full suites applies, so the required checks on `HEAD_SHA` are for the author to confirm green before merge. The touched package is `scrapers`. Its dependents (`ingestion`, `api`) import none of the new functions.

## Findings

### 🟡 Should fix

1. **The platform read does nothing under the default `--order checked`, and its link list grows without limit.**
   - `band_platform_links` is passed to every `discover_one_state` call (`load_missing_county_channels.py:2278`). It is drained only when `group_is_sites_only` is true (`:2332`). Only `largest-first` makes `sites_only` passes (`largest_first_passes`). The default is `checked` (`:2073`).
   - With the default order, every place's links are appended and never read or cleared, for the whole run.
   - The search-skip still fires from older `bronze_platform_meeting` rows, but the "read before search" step is dead code for that order. Docs say "before the band's YouTube search phase" without saying it applies to `largest-first` only.
   - Fix: pass `platform_links_out` only when the pass is `sites_only`, and state the `largest-first` restriction in both docs pages.

2. **With `--load` off, the links are fetched and thrown away.**
   - `run_platform_links_before_search(..., apply=bool(args.load))` gives `PlatformStore` `None` and `args.apply` false. `read_targets` then makes every polite request, but nothing is written (`find.py` `read_discovered_platform_links`; `run.py` `read_targets` writes only when `store is not None and args.apply`).
   - Nothing is recorded, so `has_platform_meetings` can't see the result and no search is skipped. The only effect is network load on vendor hosts.
   - Fix: skip the read when `apply` is false, or log that it was skipped.

3. **A place skipped for platform meetings is stamped as checked.**
   - The skip branch calls `report_checked(row)` (`load_missing_county_channels.py:1176`), which stamps `channel_checked_at` (`discover_progress.stamp_channel_checked`) even though no YouTube search ran.
   - The place then leaves the queue for `--recheck-after-days`. If a platform has two meeting dates but the real meeting video channel is on YouTube, discovery never looks. This may be intended, but neither the docs nor the log line says so.
   - Fix: state it in the docs, or stamp separately from "channel checked". Also say in the skip log line that the place counts as checked.

4. **`has_platform_meetings` counts future dates.**
   - The SQL in `find.has_recent_platform_meetings` (`meeting_date >= CURRENT_DATE - 30 days`) has no upper bound. Two upcoming agenda postings satisfy "recent meetings", although the docs and the function's docstring say "last 30 days".
   - A place with two scheduled-but-not-yet-held meetings skips the search with nothing recorded as held.
   - Fix: add `AND meeting_date <= CURRENT_DATE`, or document that upcoming dates count. This predates the PR, but the PR is the first caller to depend on it.

5. **Test gaps on the new control flow.**
   - `main()` is untested. That covers the "drain only after a sites-only group", "do not drain after KeyboardInterrupt (`stopped`)" and "clear after read" logic. `stopped` is only set when `KeyboardInterrupt` is raised, so a stop in the middle of a group correctly skips the read, but nothing tests it.
   - `read_discovered_platform_links` is never exercised. Its `argv` construction, `apply=False` and store close are all untested.
   - The test named `..._reads_links_then_search_skips` mocks the reader and builds `have_recent` by hand, so it proves the wiring of a fake and not the real path.
   - `discover_one_state`'s `has_platform_meetings` closure is untested: the rollback, and `None` when `progress_conn` is absent.

### 🔵 Nits

- `has_platform_meetings` (in `discover_one_state`) captures `progress_conn` at function start. `stamp_conn()` exists because `phase.conn` can be replaced after a reconnect. Use `stamp_conn()` there too, to avoid reading on a closed connection.
- `has_platform_meetings` runs a `SELECT` on `progress_conn` per place. The connection is not autocommit and the read leaves an open transaction until the next commit or stamp. A `conn.rollback()` after the read, or a batched lookup per state, would be cleaner. It is also one query per place across thousands of places.
- `survey_targets` dedupes to one target per (platform, portal), but `band_platform_links` keeps one row per (place, link). A county site and a shared portal repeat across states. Dedupe by `(jurisdiction_id, url)` before the read.
- `read_discovered_platform_links` returns `{"portals": 0, "meetings": 0}` when nothing is readable, but `summarize()` returns different keys (`meetings_read`, not `meetings`). The caller logs the dict, so the shape differs between paths. Use one shape.
- The `since_days=45` read window and the 30-day skip window are separate numbers in two files. Name one constant.
- `except Exception` in `run_platform_links_before_search` is correct, and `KeyboardInterrupt` and SIGTERM (`install_stop_handler`) pass through. The `error` key is added to the summary, but nothing reads it. A failed read is logged only as a warning.
- Test fakes (`_FakeDiscovery`) are copied three times in one file. Pull them into a fixture.
- The wording "skipped by the search phase" in `batch-jobs-discover.md` repeats the clause "A place still without a channel keeps its website check". The sentence order now reads oddly after the inserted block.

## Stop and rollback

- **Stop handling.** A SIGTERM or Ctrl-C raises `KeyboardInterrupt`. The `stopped` flag prevents the platform read after an interrupt. If the interrupt arrives during the platform read itself, `asyncio.run` cancels, `store.close()` runs in `finally`, and `read_targets` writes each portal synchronously, so the rows already read are kept. There is no stop check between portals beyond cancellation. For a large band (several thousand portals) the read can run a long time before the search phase starts. No time or portal cap is applied, and no timing was measured (see the big-jobs rule in `AGENTS.md`). The PR should say how many portals a band has and roughly how long the read takes.
- **Database safety.** The new `progress_conn` reads roll back on error. Platform writes use `PlatformStore` (the existing path). The `record_meeting_links_from_site_read` call and the new link collection are in the same `try`/rollback structure as before. No new schema, and no warehouse change outside the existing bronze tables.

## Compliance table

| Rule | Result |
|---|---|
| Issue first | Branch `feat/5154-…` and the commit message name #5154. I could not read the PR body or the issue from here, so confirm `Closes #5154` and the four parts. |
| Conventional Commits | OK: `feat(discover): …`. The agent co-author trailer was not visible in the log output I read. Confirm it is present. |
| New Python in `packages/` | OK. Nothing added to `scripts/`. |
| dbt for transformations | Not applicable. Python ingestion. |
| Docs with the change | OK. Both governed pages are updated, but they need the `largest-first` and `--load` caveats (findings 1 and 2). |
| Logging | OK. `loguru`. |
| Content safety | No new third-party media or text is surfaced. |

## Verdict

Approve with nits. Nothing blocks the merge. Findings 1 to 3 are real behaviour gaps that I would fix before or soon after merging, as a follow-up under the same story. Finding 5 is the test gap that matters most.

---
_Follow-up applied in next commit on this branch: (1) pass `platform_links_out` only on `sites_only` passes; (2) skip platform read when `--load` (`apply`) is false; (3) bound `has_recent_platform_meetings` with `meeting_date <= CURRENT_DATE`; (4) use `stamp_conn()` in `has_platform_meetings`; (5) clarify `--order largest-first --load` and check-marking in docs/log; (6) added tests for both new guards._
