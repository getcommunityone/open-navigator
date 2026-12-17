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

Each change is sent once, and changes found in the same check go in one alert. If an alert can't be sent, the next
check tries again.

**What it can't see:** a job that keeps writing its log but gets nothing done, and a machine that is off or asleep.

## What leaves the machine

Alerts go through [ntfy](https://ntfy.sh), an outside service. An alert holds the job's name, what happened and how long
it ran. The last log line, with keys, passwords and addresses masked, is written only to the local log.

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
