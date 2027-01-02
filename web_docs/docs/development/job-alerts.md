---
sidebar_position: 48
title: Job alerts
description: A check every 15 minutes that alerts the admin's phone when a long job stalls, crashes or ends, or when a disk is nearly full, and how to install, test and stop it (#4344).
---

# Job alerts

`python -m core_lib.job_watch` looks at every long job on the warehouse machine and sends one alert when something
changes. A systemd timer runs it every 15 minutes, so it doesn't need the API or the Batch jobs page to be open.

## What it watches

Any process that is writing a `.log` file under `data/cache`, whoever started it: the Batch jobs page, a terminal, an
agent or a timer. A job needs no setup beyond writing its log there. Jobs that ran under an hour are never reported.

| Alert | When |
|---|---|
| Stalled | No log line for an hour, and under 30 seconds of processor time since the last check |
| Moving again | A stalled job writes its log again |
| Failed | Its `.exit` file holds an error code |
| Crashed | A launched job (`launch_*.log`) ended without an exit code |
| Finished, or Stopped by hand | Its `.exit` file holds 0, or 130 or 143 |
| Ended | A job that keeps no `.exit` file is gone, so we can't say whether it worked |
| Disk low | C: or the Linux disk has under 10 GB free; "fine again" comes at 15 GB |
| Old version | A scheduled job's installed file no longer matches the merged one, so a fix isn't running yet. It names the job and the command that updates it, once; "up to date" comes when it is done. A job that was never installed isn't reported |
| Failed service | A watched systemd user unit (repo-tracked units plus `discover-watch` and `discover-lane`) entered `failed` state, even when it logs to the systemd journal instead of `data/cache/`. It names the unit and the `journalctl` command to inspect it, once; "recovered" comes when it leaves `failed` state |

Each change is sent once, and changes found in the same check go in one alert. If an alert can't be sent, the next
check tries again.

**What it can't see:** a job that keeps writing its log but gets nothing done, and a machine that is off or asleep.

## It restarts dead Batch jobs launches (#5051)

Each check also asks the local API for the Batch jobs launch status (`GET /api/batch-jobs/launch` on
`JOB_WATCH_API_URL`, default `http://localhost:8001`). That call is what restarts a launch that died with no exit status.
Before #5051 only the open Batch jobs page made it, so a Discover run that died at night stayed down until morning. Set
`JOB_WATCH_API_URL=0` to turn the call off. When the API is down the check logs that and goes on with its alerts. The
call stays on this machine.

## A jobs checkout that can't be used (#5668)

The scheduled jobs run from [their own checkouts](./start-all.md#the-jobs-run-from-their-own-checkout-of-main). A restart
can stop git while it moves one of them to `origin/main`. That leaves git's `index.lock` behind and the files half
changed, and every job then skipped the checkout without telling anyone.

- **An update that was cut off is put right by the next job.** That is a lock older than the machine's last start, with no
  process holding it. The half-changed files go into a git stash ("jobs checkout …: update cut off by a restart"), the
  lock is renamed `index.lock.cut-off-<time>`, and the checkout moves to `origin/main`. Nothing is deleted. See what was
  kept with `git stash list`.
- **Any other change is left alone.** The job uses the next checkout, and the owner gets one alert a day that says which
  checkout has changes, whichever job finds it.

## What leaves the machine

Alerts go through [ntfy](https://ntfy.sh). Since #4944 they go to our own ntfy server on this machine, reached by the
owner's phone over Tailscale, so they no longer pass through the public ntfy.sh service (see
[Self-hosted ntfy server](#self-hosted-ntfy-server-4944)). Without `NTFY_HOST` set, they still go to ntfy.sh. An alert
holds the job's name, what happened and how long it ran. The last log line, with keys, passwords and addresses masked,
is written only to the local log.

## Self-hosted ntfy server (#4944)

**Why:** the free ntfy.sh plan allows 250 messages a day from one address. Every agent sends an alert when a PR merges,
and 144 PRs merged on 2026-12-18, so we were near the cap. The paid plans are $6, $12 or $25 a month (2,500, 20,000
or 50,000 messages a day). Our own server costs nothing and has no daily cap.

**How it works:**

- `ntfy-server.service` (in `packages/core-lib/systemd/`) runs the official ntfy image, pinned to a release, in Docker.
  It listens on `127.0.0.1:8095` only, so nothing else on the network can reach it.
- `tailscale serve` puts it on this machine's Tailscale name over HTTPS, reachable only from devices signed in to our
  tailnet. The ntfy Android app keeps its own connection to it, so alerts arrive at once without Google or ntfy.sh.
  (An iPhone would need ntfy.sh as a relay for wake-ups; we don't set one.)
- Nobody reads or writes without a login (`auth-default-access: deny-all`, sign-up off). The `owner` login is for the
  phone app; the `alerts` login can read and write only the alert topic and its reply topic, and agents use its
  token.
- Messages are kept 72 hours, so the phone gets what it missed while offline. Data (messages, logins, attachments)
  lives in `~/.local/share/open-navigator/ntfy`, outside git.

**Settings on this machine** (never committed, never pasted into a chat):

| File | Holds |
|---|---|
| `~/.config/open-navigator/ntfy/server.env` | `NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net`, the address the phone uses |
| `~/.config/open-navigator/ntfy/logins.env` | the `owner` and `alerts` passwords, the `alerts` token and the reply topic (mode 600) |
| `~/.config/open-navigator/job-watch.env` | `NTFY_HOST` (the same address as `NTFY_BASE_URL`), `NTFY_TOKEN`, `NTFY_REPLY_TOPIC` and the topic |

**Set up once:**

1. Install Tailscale in WSL and sign in: `sudo tailscale up --operator=$USER`. Install Tailscale on the phone and sign
   in to the same account.
2. Publish the server on the tailnet: `tailscale serve --bg http://127.0.0.1:8095`. `tailscale serve status` shows
   the HTTPS address.
3. Put that address in `server.env` and as `NTFY_HOST` in `job-watch.env`, then install and start the server:
   `.venv/bin/python -m core_lib.systemd_units install ntfy-server && systemctl --user enable --now ntfy-server`.
4. In the ntfy app: Settings → Manage users → add the address with the `owner` login, then Settings → Default server
   → the same address, and subscribe to the topic.

| To | Run |
|---|---|
| Check it is up | `curl -s http://127.0.0.1:8095/v1/health` (`{"healthy":true}`) |
| Check it is locked | `curl -s -o /dev/null -w '%{http_code}' -d x http://127.0.0.1:8095/test` (`403`) |
| See its log | `journalctl --user -u ntfy-server --since today` |
| Add a login | `docker exec -it ntfy-server ntfy user add <name>` |
| Stop it | `systemctl --user disable --now ntfy-server` (alerts then fail until `NTFY_HOST` is removed) |

To go back to ntfy.sh, remove `NTFY_HOST` and `NTFY_TOKEN` from `job-watch.env`.

## Install, check and stop

The timer runs while WSL is up and you are signed in. `loginctl enable-linger` keeps it running after you sign out.

Put the ntfy topic in `~/.config/open-navigator/job-watch.env` as `JOB_WATCH_NTFY_TOPIC=…`. Anyone who knows a topic can
read it, so use a long random name and never commit it. Without it, alerts are only logged.

| To | Run |
|---|---|
| Install | `cp packages/core-lib/systemd/job-watch.* ~/.config/systemd/user/ && systemctl --user daemon-reload && systemctl --user enable --now job-watch.timer` |
| See what it would send | `.venv/bin/python -m core_lib.job_watch --dry-run` |
| Send a test alert | `systemd-run --user --wait -p EnvironmentFile=$HOME/.config/open-navigator/job-watch.env --working-directory=$PWD .venv/bin/python -m core_lib.job_watch --test` |
| See past alerts | `journalctl --user -u job-watch.service --since today` |
| Stop it | `systemctl --user disable --now job-watch.timer` |

## Plain-language ntfy alerts with screenshots (#4904)

`core_lib.notify.ntfy` adds the plain-language alert format used in Research Forge (`gemma-developer-agent`):

- **Title:** what happened, in ordinary words.
- **Line 1:** what it means for us.
- **Last content line** (before an optional `[ref]`): `You need to: nothing` or `You need to: <one action>`.
- **Times:** Central (`12:46 PM Central`).
- **Priority:** loud (`high` / `urgent`) only when `You need to` is not `nothing`.

| Function | Priority | When to use |
|---|---|---|
| `needs_you(title, body, action_id, screenshot=...)` | `high` (or `urgent` with no `action_id`) | Action needed. Yes/No HTTP buttons are sent **only** when `NTFY_TOKEN` is set; on public topics only a No button and a PIN instruction are sent. |
| `result(title, body, screenshot=...)` | `default` | Outcome with `You need to: nothing`. |
| `daily(body, screenshot=...)` | `low` | Morning update (`Morning update`). |

Environment variables (values never logged or committed):

- `NTFY_TOPIC` (falls back to `JOB_WATCH_NTFY_TOPIC`, so `~/.config/open-navigator/job-watch.env` works as-is)
- `NTFY_REPLY_TOPIC` (optional, for Yes/No action replies)
- `NTFY_TOKEN` (optional bearer token for access-controlled topics)
- `NTFY_HOST` (falls back to `JOB_WATCH_NTFY_SERVER`, default `https://ntfy.sh`)

### Screenshots (private Google Drive)

`core_lib.notify.screenshot` captures a public local frontend route (default `http://localhost:5173/`) into
`data/cache/ntfy_screenshots/` with Playwright. Admin routes (`/admin`, `/api/admin`) are refused by default.
Screenshots are uploaded privately to `gdrive:open-navigator-screenshots/ntfy` with `rclone copyto` (never
`rclone link`, never changing sharing permissions), and only the owner-only Drive file URL
(`https://drive.google.com/file/d/<ID>/view`) is included in the message text.

On a public ntfy topic (when `NTFY_TOKEN` is unset), `core_lib.notify.ntfy` **refuses** to attach raw image bytes.
Raw `PUT` image attachments are sent only when `NTFY_TOKEN` is set. If capture or upload fails, the alert is still
sent as plain text.

Optional environment variables:

- `NTFY_DRIVE_REMOTE` (default `gdrive:`)
- `NTFY_DRIVE_SCREENSHOT_FOLDER` (default `open-navigator-screenshots/ntfy`)

```bash
.venv/bin/python -m core_lib.notify.screenshot --route /
```

### Morning brief timer

`core_lib.notify.daily_brief` sends one low-priority ntfy update at **7:05 a.m. Central** (or hourly when the
`hourly.conf` timer drop-in is installed) summarizing the 5 pipeline stages from the local API
(`GET <api_url>/api/batch-jobs?cohort=all&detail=summary`), live `systemd --user` status for active pipeline jobs
(`discover-watch.service`, `openpublica-nightly.service`, `gemini-free-daily.service`, `topic-nightly.service`,
`news-nightly.service`, `archive-meetings-nightly.service`, `platform-nightly.service`, `officials-nightly.service`), `topic-nightly`, local news, and
stalled jobs/low disks (plus `city_batch_load` when runs exist in the last 24 hours).

**Local news (#5673).** The "Local news:" line says when [`news-nightly`](../data-sources/local-news-nightly.md) last ran
and how many headlines it added, and passes on a problem at the Internet Archive. With no good run for more than 26
hours, the brief starts with "Local news: no good run in over 26 hours.", and the first such brief from 7 a.m. Central is
sent as urgent. Before the job's first run the line says no run is recorded, and nothing is urgent.

**Meeting sites (#5725).** The "Meeting sites:" line says when
[`platform-nightly`](meeting-platform-readers.md#the-nightly-read-5725) last ran, how many sites it read and how many new
agendas, minutes and meetings came in, how many refused us, which platforms were stopped or not asked for that, and how many
sites are still due. A failed or skipped night says so. With no good
run for more than 26 hours, the brief starts with "Meeting sites: no good run in over 26 hours.", handled as for local
news.

**Council lists (#6065).** The "Council lists:" line says when
[`officials-nightly`](official-directory-pages.md#every-night-with-history-6065) last ran, how many councils and websites it
read, how many councils changed, and how many websites refused us. With no good run for more than 26 hours, the brief starts
with "Council lists: no good run in over 26 hours.", handled as for local news.

**Too low (#5666).** A job can end with "success" and still do almost nothing: YouTube blocked the caption job on five runs
from 2026-12-26 to 2026-12-29, and each one ended normally. So the brief compares the last 24 hours with a fixed minimum
(`MIN_24H` in `daily_brief.py`) and starts with "Too low:" when a stage is under it. The first such brief from 7 a.m.
Central is sent as urgent, once a day; the others stay quiet.

| Stage | Least in 24 hours |
|---|---|
| Places searched (until none are left) | 1,500 |
| New videos | 100 |
| New transcripts | 500 |
| Meetings with speakers labelled | 50 |

When Pillow is installed and the local API responds, it renders a clean, mobile-readable PNG status card
(`render_pipeline_card`, aggregate counts and status badges only — no `/admin` URLs, credentials, or personal data)
and uploads it privately to `gdrive:open-navigator-screenshots/ntfy`; otherwise it falls back to the public `/`
homepage screenshot.

```bash
.venv/bin/python -m core_lib.notify.daily_brief --dry-run
.venv/bin/python -m core_lib.notify.daily_brief --dry-run --no-pipeline
.venv/bin/python -m core_lib.systemd_units install ntfy-daily-brief
```

## Small-batch city data loads (#4904)

`hosting.city_batch_load` coordinates small rotating batches of cities (default 5) so incremental progress reaches
the local frontend quickly:

1. Picks the next `--batch-size` cities from `data/cache/city_batch_load/queue.json` (or explicit `--cities`).
2. Optionally runs a guarded dbt build (`--selector` or `--models`) through `hosting.dbt_guard` (local warehouse only).
3. Calls `hosting.warm_api.move_cache_version` and warms the shared home page paths so `http://localhost:5173/` shows updates right away.
4. Captures a local frontend screenshot and sends a plain-language ntfy update (`result` on success, `needs_you` on failure).
5. Appends the run to `data/cache/city_batch_load/runs.jsonl` and advances the rotation cursor on success.

```bash
.venv/bin/python -m hosting.city_batch_load --dry-run --batch-size 5
.venv/bin/python -m hosting.city_batch_load --batch-size 5 --selector nightly_meetings_topic_nightly
.venv/bin/python -m hosting.city_batch_load --cities tuscaloosa-al,atlanta-ga --no-dbt
```

`nightly_meetings_topic_nightly` leaves out the seven topic and recorded-meeting tests that the topic nightly's second step
runs (#5067). A city batch has no such step, so they run at the next topic nightly.
