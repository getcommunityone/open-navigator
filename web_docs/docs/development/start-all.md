---
sidebar_position: 11
title: Starting and stopping the local app
description: ./start-all.sh clears its ports, starts the API and web app without asking anything, and checks they answer (#787). The docs site stays off until someone presses Start docs (#4382).
---

# Starting and stopping the local app

Issue [#787](https://github.com/getcommunityone/open-navigator/issues/787).

## Run it

```bash
cd ~/projects/open-navigator
./start-all.sh
```

That is the whole procedure. It does the following, in order, and never asks a question:

1. Checks the `.venv` and the `node_modules` folders (installs the Node ones if missing).
2. Stops this repo's leftover dev processes (`vite`, `npm run dev`, `npm start`, `main.py serve`, `uvicorn api.main`,
   `hosting.docs_launcher`, `docusaurus`) even when they hold no port. A Vite that hung during startup never binds 5173, so freeing ports alone
   would miss it. It only touches processes whose working directory is inside this repository, never other projects.
3. Frees ports **3000** (docs), **5173** (web app) and **8001** (API). It asks old processes to stop, forces them
   if they ignore that, and waits until each port is really free. If a port stays busy it stops with the PID.
4. Starts the API, the web app and the docs button page, in a `tmux` session named `open-navigator` (or as background
   processes when `tmux` is missing or `START_ALL_NO_TMUX=1` is set). Before step 2 it ends an old `tmux` session of
   that name, in both modes, because that session's windows would hold the ports.
5. Waits up to 90 seconds for `http://localhost:8001/docs` and `http://localhost:5173/` to answer, and prints
   `OK` or `FAILED` for each one, with the last lines of its log when it fails.

It exits `0` only when the API and the web app both answer. The docs page is reported but never fails the run.

## The docs site is off by default

The docs site can take several GB of memory (6.2 GB after a day and a half on 2026-12-17), so `./start-all.sh` doesn't
start it ([#4382](https://github.com/getcommunityone/open-navigator/issues/4382)). Port 3000 shows a small page instead:

1. Open `http://localhost:3000`, or any docs address on that port.
2. Press **Start docs**. Nothing answers on the port while the docs start, for a minute or two.
3. The page opens the docs address you asked for when it is ready.

To turn the docs off again, press Ctrl+C in the `Docs` window of the `tmux` session, or run `./start-all.sh` again. When the
docs stop for any reason, the button page comes back. The page is `packages/hosting/src/hosting/docs_launcher.py`. It listens
on this machine only and ignores a press sent by another website.

## Options

| Option | Effect |
|---|---|
| `--attach` | Attach to the `tmux` session at the end (the old behavior). |
| `--with-docs` | Start the docs site straight away, without the button. |
| `--no-docs` | Leave port 3000 empty: no docs and no button page. |

`START_ALL_SESSION` sets the session name (default `open-navigator`). It exists for the script's own tests
(`tests/test_start_all_787.py`), which run a copy of the script in a temporary folder with their own ports, their
own session name and a stand-in `tmux`. Before that, running the root tests ended the developer's real session and
with it the API, the web app and the docs (#1753).

## Nightly timers

Jobs that run on this machine on their own, as systemd user timers. None of them publishes to Neon or Lakebase. Their
unit files live in the repo (`packages/*/systemd/`); `python -m core_lib.systemd_units` installs them and says which
installed copies differ from the repo (#4897).

| Timer | When | What it does | Docs |
|---|---|---|---|
| `warehouse-backup` | 10:00 p.m. to 1:50 a.m. Central | Copies every warehouse table dbt can't make again whole to the private Google Drive folder, a part each night until the copy is whole; it only reads the database (#5464) | `web_docs/docs/deployment/backups.md` |
| `officials-nightly` | 12:45 a.m. Central | Reads the council lists that are due on governments' own websites, and archive.org's old copies of them, and keeps every read with its date (#6065) | `official-directory-pages.md`, "Every night, with history" |
| `platform-nightly` | 1:55 a.m. Central | Reads new agendas, minutes and upcoming meetings from the meeting platforms that are due, reads the files' text and picks the agenda items, then rebuilds the meeting lists (#5725) | `meeting-platform-readers.md`, "The nightly read" |
| `archive-meetings-nightly` | 2:00 a.m. Central | Lists new town meetings on archive.org, gives each its town, and loads their transcripts (#5699) | `internet-archive-community-media.md` |
| `openpublica-nightly` | 3:00 a.m. Central | Pulls new Open Publica meetings and transcripts into bronze, then rebuilds their serving models (`openpublica-nightly-dbt`, #4231) | `web_docs/docs/data-sources/openpublica.md` |
| `news-nightly` | 4:00 a.m. Central | Reads local news from the papers' feeds and the Internet Archive's nightly read, then rebuilds the town pages' news (#5673) | `web_docs/docs/data-sources/local-news-nightly.md` |
| `topic-nightly` | 5:30 a.m. Central | Tags the night's transcripts with topics and appends the finished week's edition (#4582) | `nightly-rebuild-guard.md`, "Topics are tagged each morning" |
| `side-vote-score-nightly` | 12:00 a.m. Pacific | Scores newly captioned 2026 meetings so the free Gemini list keeps refilling (#4931) | `batch-jobs-stage-counts.md`, "The timer" |
| `gemini-free-daily` | 12:30 a.m. Pacific | Gemini audio pass on the free keys' daily quota, then loads the new turns (#3973) | `batch-jobs-stage-counts.md`, "The timer" |
| `gemini-free-watch` | every 30 minutes | Starts the free Gemini pass again if it stopped with quota left, and sends a phone alert when it finishes nothing for 3 hours (#5214) | `batch-jobs-stage-counts.md`, "Lost days" |
| `coverage-report` | 7:30 a.m. Central | Builds the day's coverage snapshot and emails it; with `EMAIL_TRANSPORT` unset it only logs the email (#4445) | `coverage-daily-report.md` |
| `ntfy-daily-brief` | 7:05 a.m. Central | Sends a low-priority ntfy morning update with a local frontend screenshot (#4904) | `job-alerts.md` |
| `runtime-backup` | 12:20 p.m. Central | Copies the live app's own tables (accounts, readers' answers) to a private folder and keeps 30 days; it only reads the live database (#1775) | `web_docs/docs/deployment/backups.md` |
| `job-watch` | every 15 minutes | Sends a phone alert when a long job ends or stalls | `job-alerts.md` |

To install only the meeting platform timer: `python -m core_lib.systemd_units install platform-nightly`. To turn it
off: `systemctl --user disable --now platform-nightly.timer`.

Check every timer against the repo, and install what is missing or changed:

```bash
python -m core_lib.systemd_units status            # installed or not, same or different, enabled, next run
python -m core_lib.systemd_units install --dry-run # what it would change
python -m core_lib.systemd_units install           # copies, reloads systemd, enables new timers
```

`install` keeps a dated copy of each installed file it replaces in `~/.config/systemd/user/.open-navigator-backup/`;
to undo, copy it back and run `systemctl --user daemon-reload`. A timer that is already installed keeps its state, so a
timer you turned off stays off. The continuous YouTube crawler (`youtube-continuous.service`) runs all the time, so it
is installed only by name and never started by this command (`youtube-continuous-crawl.md`).

### When every job freezes at once

On 2026-12-22 the network inside WSL stopped answering soon after the PC woke from sleep, and stayed that way until the
machine was restarted the next day (#5106). Anything that used the internet hung, even calls with a time limit, and the
stuck processes could not be killed. No alert went out, because alerts use the same network.

- **How to tell:** `journalctl --user -u job-watch` shows `Failed with result 'timeout'` every 15 minutes and
  `remains running after unit stopped`.
- **What ends it:** restart WSL (`wsl --shutdown` in Windows), which stops everything running in it.
- **How to avoid it:** keep the PC from sleeping while jobs run. No timer runs while it sleeps, either.

`hosting.dbt_guard` turns off dbt's usage statistics, so a dbt run doesn't need the internet.

### The jobs run from their own checkout of `main`

The timers don't run from `~/projects/open-navigator`. That checkout is where people and agents work, so it may be on
any branch, and a job started from it ran whatever code that branch held (#4933). Each job runs instead from
`~/projects/open-navigator-jobs`, a locked, detached worktree that nobody edits:

- Each unit starts its job with `python -m core_lib.jobs_checkout run --job <unit> -- -m <module>`, which fetches
  `origin/main`, moves the checkout to it and then becomes the job.
- A running job's files never change under it, and it doesn't keep the next job on old code (#5077). Each checkout has
  its own lock (`~/.cache/open-navigator/jobs-checkout.lock`, `jobs-checkout-2.lock`, …), held while a job runs from it.
  When the first checkout is held on older code (the Gemini pass runs most of the day), the next job uses
  `~/projects/open-navigator-jobs-2`, then `-3`, made the first time they are needed (about 220 MB each). If all three
  are held on older code, the job runs on the least old one and logs a warning with the number of commits behind.
- If the first checkout is missing, the fetch fails or no checkout can be moved, the job doesn't run and a job alert
  names the job and the problem (once a day for the same one; the topic comes from
  `~/.config/open-navigator/job-watch.env`, as in `job-alerts.md`). A checkout with edits is skipped and never
  overwritten; `status` says which one, and the owner gets one alert a day about it. An update that a restart cut off is
  put right by the next job ([Job alerts](./job-alerts.md#a-jobs-checkout-that-cant-be-used-5668), #5668). Three steps still run after a failed update, on the `main` the first
  checkout already has (`--even-if-stale`): `job-watch`, `openpublica-nightly`'s closing `speaker_names`, and
  `gemini-free-daily`'s closing `load_pass2`, which only loads turns already written.
- Its `.venv` uses the main checkout's installed libraries, with the jobs checkout's own `packages/*/src` first, and
  `.env`, `data/cache`, the dbt profile and packages, and the YouTube cookies file are links back to the main checkout.
  Logs still go to `~/projects/open-navigator/data/cache/`.
- `youtube-continuous.service` still runs from the main checkout: it never stops, so it would hold a checkout forever.

Set it up once, then check it:

```bash
python -m core_lib.jobs_checkout setup    # worktree, links and .venv
python -m core_lib.jobs_checkout status   # each checkout: where it is, its commit, how far behind origin/main
python -m core_lib.systemd_units status   # ends with the same lines
```

Install the units from a clean checkout of `origin/main`, never from a branch:
`python -m core_lib.systemd_units --repo-root <that checkout> install`. To go back to running from the main checkout,
restore the backed-up unit files as described in the paragraph before this section.

Install the topic timer, see when it runs next, read its last run, run it once now, and turn it off:

```bash
make topic-nightly-install
systemctl --user list-timers topic-nightly.timer
journalctl --user -u topic-nightly.service -n 50
tail -n 1 data/cache/topic_nightly/runs.jsonl
make topic-nightly
systemctl --user disable --now topic-nightly.timer
```

When another dbt build holds the lock at 5:30, that morning is skipped and the next one catches up. A failure sends a
job alert (set `JOB_WATCH_NTFY_TOPIC` in `~/.config/open-navigator/job-watch.env`, as in `job-alerts.md`).

## Stop it

```bash
./stop-all.sh
```

## When something fails

- Read the `FAILED` lines: they show the end of `logs/api.log` or `logs/dashboard.log`.
- The web app uses `strictPort`, so it **fails** if 5173 is taken instead of moving to 5174. Google sign-in
  redirects to 5173, so a hop would break login without an error.
- Run it from the folder that has the `.venv`. A second git worktree needs its own `.venv`
  (`./install.sh`), or run from the original folder.
- A worktree may link its `web_app/node_modules` to the main checkout's. A preview started there keeps Vite's prepared
  libraries in its own `web_app/.vite-cache` (`web_app/previewCache.ts`, #5723), so it doesn't clear the ones the site on
  port 5173 is using.
