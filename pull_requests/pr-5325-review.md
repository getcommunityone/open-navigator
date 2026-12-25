---
pr: 5325
issue: 5317
branch: fix/5317-bound-priority-catalog-lock
title: "fix(scrapers): bound catalog runtime and yield youtube.lock overnight"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: claude-cli (cross-model review)
verdict: approve-with-nits
---

# PR #5325: bound catalog runtime and yield youtube.lock overnight (closes #5317)

## Summary

The batch `youtube_run_priority_states_last_n.sh catalog` run held `~/.cache/open-navigator/youtube.lock` for hours.
That starved the daily 2:15 AM `youtube-new-videos.service`, which exited `75/TEMPFAIL` on Dec 24 and Dec 25.

The PR adds a new package module, `scrapers.youtube.lock_window`. It is a pure-Python check with an argparse CLI.
Exit 0 means keep running, 10 means yield, and 2 means bad arguments.

The shell script calls it before the catalog starts and before each jurisdiction. It then returns, or `break`s out of the
loop, so the script ends with exit 0 and the lock is released. Defaults apply only when `STEP=catalog`:
`MAX_HOURS=4` and `YIELD_WINDOW=02:00-05:30` (local time). The docs page and 5 tests are included.

Changed files:
- `packages/scrapers/scripts/youtube_run_priority_states_last_n.sh`
- `packages/scrapers/src/scrapers/youtube/lock_window.py`
- `packages/scrapers/tests/test_youtube_lock_window_5317.py`
- `web_docs/docs/development/youtube-continuous-crawl.md`

(Compare with `origin/main...HEAD`. A plain `origin/main..HEAD` diff also shows unrelated reverse-diffs, because `origin/main` has moved on. The branch itself has one commit and four files.)

## Rubric

| Check | Result |
|---|---|
| Issue linked and closed (#5317) | ✅ |
| New Python in `packages/`, nothing added to top-level `scripts/` | ✅ The module is `packages/scrapers/src/scrapers/youtube/lock_window.py`. The shell edit is in the existing `packages/scrapers/scripts/` file. Nothing was added to the frozen `scripts/` tree. |
| Secrets, PII, fabricated data | ✅ None. The diff has no keys, tokens or personal data, and shows no numbers to users. |
| Destructive actions | ✅ None. The lock file is not unlinked. The change only ends a run early and exits 0. |
| Neutrality, privacy, scraping rules | ✅ Not touched. The change reduces crawl time and adds no new fetching. |
| Conventional Commit and branch name | ✅ `fix/5317-bound-priority-catalog-lock` |
| Docs updated with the change | ✅ `youtube-continuous-crawl.md` |
| Conflict with "never run whole suites locally" | ✅ The tests are one file and the subprocess test uses a stub Python. |

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

1. **A yielded run exits 0, and the next run starts from the top of the same list.** In `run_catalog`, a yield `break`s and
   the script ends with "Done" and exit 0. The per-jurisdiction loop has no cursor. If `load_youtube_events_to_postgres.py`
   does not skip recently-cataloged channels, every 4-hour run covers the same first jurisdictions and never reaches the
   tail. Callers such as the batch-jobs API also see a clean success for a partial run.
   Please confirm the loader skips already-done channels, or print a distinct line such as
   `yielded after N of M jurisdictions` so the status page can tell a yield from completion.
2. **Bad values fail open.** `should_yield_lock` treats any lock_window failure, including exit 2 for a typo like
   `YIELD_WINDOW=2-5`, as "continue", with a warning on every jurisdiction. The guard is silently off, which is the
   original bug. Validate once at script start, or exit on exit code 2.
3. **No margin before the 02:15 timer.** The check runs only between jurisdictions. A jurisdiction that starts at 01:59 can
   run past 02:15, and `run_with_vpn_retry` can loop forever on VPN-down (exit 5). Start the window earlier (for example
   01:30), or document the limit. Note that `systemd` `TEMPFAIL` retries may or may not cover this.
4. **`all` (the API's Run-all path) is not bounded.** Defaults apply only for `STEP == catalog`. `all` also takes
   `youtube.lock` and calls `run_catalog`, but `MAX_HOURS` and `YIELD_WINDOW` stay empty, so the same starvation can occur.
   If that is deliberate, say so in the docs. Otherwise apply the yield window to catalog-in-`all` too, and make sure a
   yield skips the captions and analyze stages instead of continuing into them.

### 🔵 Nits

- **Release of fd 9 on exit 0: correct.** `exec 9>>` is held for the whole process. On exit the kernel closes fd 9 and the
  flock is released. `should_yield_lock` returns 1 inside `if`, so `set -e` does not trip. The lock file is not unlinked.
  Two inherited-fd points, neither blocking:
  - The `lock_window` child and the `done < <(list_jurisdictions)` producer inherit fd 9 (it is not close-on-exec). The
    producer could briefly outlive the script after a `break`, until SIGPIPE or its DB query ends, so the lock may free a
    few seconds late. The same applies to any lingering child. You could run `list_jurisdictions` with `9>&-` to avoid it.
- **`break` with `done < <(…)`: fine.** The loop runs in the main shell, not a subshell, so `break` ends it and
  `run_catalog` returns 0. The producer's exit status is ignored. The DRY_RUN branch uses `list_jurisdictions | while`, but
  it has no yield check and does not need one.
- **Overnight wrap: correct.** `_in_window` handles `start >= end` with `current >= start or current < end`, and
  `23:30-05:30` is tested. The `02:00-05:30` bounds are inclusive at the start and exclusive at the end, and the tests cover
  both. Local time uses `datetime.fromtimestamp(now).astimezone()`. It does not apply to DST transitions, but that is
  harmless here.
- **The yield window is spelled with `-`, so an ISO-offset value like `02:00-05:30` is fine.** `parse_hhmm_window` splits
  once, so negative-offset syntax is not a concern.
- **The `0` value.** `MAX_HOURS=0` means disabled, but the docs only mention `off`. The parser accepts `0`, `off`, `none`
  and `false`. List them in the docs.
- **The usage comment in the script header still points at the old
  `packages/scrapers/src/scrapers/youtube/run_priority_states_last_n.sh` path.** That predates this PR.
- **`os.sys.executable` in the test** works only because `os` imports `sys`. Use `import sys; sys.executable`.
- **A comment in the test is stale.** It mentions "short sleep-free yield" but then sets `MAX_HOURS=1` with a fake
  `date`.
- **No exit-code case for a short run.** A run that finishes naturally before 4h or the window should still be unaffected.
  A small test with `MAX_HOURS=off YIELD_WINDOW=off` would show that.

## Tests

- `test_parse_hhmm_window`, `test_should_yield_on_max_hours`, `test_should_yield_on_window_including_overnight` and
  `test_cli_exit_codes` cover parsing, the 4h boundary, the window edges, an overnight window and the CLI exit codes (0, 10, 2).
- `test_priority_script_syntax_and_yield_releases_lock` runs `bash -n` and then the real script with a stub Python and a fake
  `date`, `DRY_RUN=1`. It asserts exit 0 and the yield message, then checks that `continuous.youtube_lock(lock_file,
  wait_seconds=0)` can take the lock. This proves release on exit 0, but it would also pass if the script exited 0 for any
  other reason. The "yielding youtube.lock" assertion is what ties it to the yield path.
- Not covered: the mid-loop `break` (the test yields at the first check), the `all` step, and the fail-open path from finding 2.
- I did not run the tests in this review, because the sandbox refused `flock` and `pytest`. Run
  `flock /tmp/open-navigator-tests.lock nice -n 10 pytest packages/scrapers/tests/test_youtube_lock_window_5317.py` and
  confirm GitHub CI is green before merging.

## Verdict

**approve-with-nits.** The change is small, in the right place (`packages/`, not `scripts/`), and has no secret, PII,
fabricated-data or destructive issues. The lock is released on exit 0, the overnight window wraps correctly, and
`break` out of the `done < <(…)` loop is safe. Findings 1 to 4 are worth fixing or recording in a follow-up before the next
overnight run, mostly so a yield cannot hide partial work or silently turn off. None block the merge.

## Follow-up applied
- Invalid `MAX_HOURS` / `YIELD_WINDOW` (exit 2) now fails fast instead of failing open.
- Closed inherited fd 9 on `list_jurisdictions` (`9>&-`).
- Replaced `os.sys.executable` with `sys.executable` in tests.
