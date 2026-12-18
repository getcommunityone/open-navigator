---
sidebar_position: 37
title: Running the nightly crawl from a phone
description: Start the meeting crawl, dbt rebuild and Neon publish on the WSL laptop from a phone, with Claude Code Remote Control and the /nightly-crawl command.
---

# Running the nightly crawl from a phone

The crawl has to run on the laptop: YouTube captions need its residential connection and VPN, and the build needs the
local warehouse on port 5433. `/nightly-crawl` runs every step there, and Claude Code's Remote Control lets you start
and watch it from your phone ([#395](https://github.com/getcommunityone/open-navigator/issues/395)).

## In short

1. At the laptop, in the WSL terminal: `cd` into the repo, then `claude remote-control --name "open-navigator WSL"`.
   Leave it open.
2. On your phone: Claude app → **Code** → the session with the green dot.
3. Type `/nightly-crawl`. Add `skip-youtube` to skip the YouTube step, or `publish-only` to only sync and check.

It reports one line per step and stops before publishing if anything fails. Step 4 uses the `nightly_safe`
selector and `python -m hosting.nightly_guard` so protected models are not rebuilt and a gold shrink stops the
publish ([#1825](https://github.com/getcommunityone/open-navigator/issues/1825),
[Nightly rebuild guard](./nightly-rebuild-guard.md)). Step 5 waits for the owner's word in that session before
touching Neon. After the load, it also rebuilds the served models tagged `serving` (`dbt build --select tag:serving`;
the seven protected end tables such as `meeting_browse` and `event_decision` are not among them, so they don't change on
a normal night: [#4487](https://github.com/getcommunityone/open-navigator/issues/4487)), then
`python -m hosting.serving_build_check` reports `served models built: N of M` and names any served table that didn't
build, so no page shows a week-old count ([#2971](https://github.com/getcommunityone/open-navigator/issues/2971)).
The Neon sync refuses to go past 480 MB ([size check](./neon-serving-scope.md)).

<details>
<summary>First-time setup</summary>

- **Claude Code 2.1.51 or later** in WSL (`claude --version`), signed in with the claude.ai account. Install or
  update: https://code.claude.com/docs/en/setup
- **Remote Control everywhere (optional):** in Claude Code, `/config` → "Enable Remote Control for all sessions".
- **Keep the laptop reachable:** Windows set to never sleep while plugged in, the VPN connected, and the terminal left
  open (closing it ends the WSL session). A session ends after about ten minutes offline.
- **YouTube:** `PROXY_USER_NAME` and `PROXY_PASSWORD` (Webshare) in `.env`, and a `youtube_cookies.txt` less than a
  week old. If the VPN runs on Windows, a proxy inside WSL is at the Windows host IP, not `127.0.0.1`.

</details>

<details>
<summary>Why not a cloud scheduled task</summary>

A cloud scheduled task can link to the laptop, but its shell is a sandboxed Linux machine: it sees only shared
folders, can't reach services on the laptop's `localhost` (the warehouse), and its internet goes through an
allow-list, not the VPN. Remote Control runs Claude Code in WSL itself, so it has everything the terminal has.

</details>

<details>
<summary>What the steps are</summary>

The command file is [`.claude/commands/nightly-crawl.md`](https://github.com/getcommunityone/open-navigator/blob/main/.claude/commands/nightly-crawl.md):

0. Preflight (clean tree, warehouse, proxy and cookies).
1. Tuscaloosa agendas (CivicClerk, the last 60 days, so amended agendas are re-read). The SuiteOne portal is dead since November 2026 (#442); the SuiteOne documents already collected stay (#2261).
2. Epoch AI data center sites.
   - 2b. News items from GDELT's bulk files, picking up after the last file landed
     ([News and podcast linking](./news-podcast-linking-design.md)). A failure here is reported and the run goes on.
3. The YouTube crawl and Gemini analysis, with the careful defaults.
   - 3d. Re-apply the reviewed YouTube attribution fixes the catalog overwrites (#2083).
4. The dbt rebuild (`nightly_safe` + nightly guard, then `tag:serving`), then `apply_column_comments` (#4240, #1825).
5. The Neon publish under the budget, only after the owner says to publish in that session (#1825).
6. A check of the live data center endpoints.

</details>
