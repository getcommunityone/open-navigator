# AGENTS.md

Rules for every coding agent working in this repository (Claude Code, Codex, Cursor, Copilot and others), and for
people too. `CLAUDE.md` imports this file. Read `CLAUDE.md` as well: it holds the architecture, data, UX,
documentation and commit rules, and they apply to every agent.

## Nonprofit and neutral: information and research only

**CommunityOne is a 501(c)(3) nonprofit. Everything we publish is for information and research only. We take no position
on legislation, ballot measures, candidates, parties or religion (owner, 2026-12-17, #4310).** This covers the site, the
API, chat and MCP answers, alerts, newsletters, social posts, docs and AI prompts. The laws behind it, with sources:
[Nonprofit law and neutrality](web_docs/docs/development/nonprofit-law-and-neutrality.md). When a rule and a task
conflict, the rule wins: stop and ask the owner.

- **Candidates: never.** Nothing for or against a candidate or party, and nothing that has that effect: no
  endorsements, ratings, scorecards or "best match". The law bans this outright for a 501(c)(3). Show every candidate in
  a race the same way, from the record.
- **Legislation and ballot measures: show the record, never a side.** Say what a measure does, its status and what people
  said for and against it, with sources. Never say it should pass or fail, and never ask readers to support or oppose it.
  Contact tools (call, email, attend, comment) use the same neutral words for everyone and never fill in a position.
- **Religion: every faith, and none, is treated alike.** Use "Places of worship" as the label for the group, not
  "Churches". Never rank, rate or recommend one, never guess a faith from a name, and never tie a faith to a person
  (see "Privacy and data ethics").
- **A listing is not an endorsement.** This holds for nonprofits, places of worship, companies and advocacy groups. A list
  of groups on one side of an issue says so, and shows the other side's groups the same way, or says we have none on
  record.
- **No church or political giving (owner, 2026-12-17, #4310).** No give link, button, total or request for a place of
  worship or other religious organization, a candidate, a party, a PAC, a ballot measure campaign or an advocacy group
  that isn't a 501(c)(3). If we can't tell what kind of organization it is, there is no give link. Changing this takes a
  lawyer's written answer, recorded on the linked page, and then the owner's yes: we have to be 100% sure.
- **Places of worship: what they do on our topics.** A page may show how a place of worship works on one of our topics (a
  food pantry, a shelter, words from a public meeting) and link to its events about a topic. It never lists or promotes
  worship services, religious classes or fundraisers, or an event for a candidate, party or ballot measure. If we can't
  tell what an event is, leave it out. The same rules apply to every faith.
- **Giving.** Offer a give link only for an organization matched to its own EIN on the current IRS list. We never hold
  another organization's money. Places of worship don't have to file a yearly return with the IRS, so a missing one is
  "not required to file", never a warning. A new way to give, or a new kind of recipient, waits for the owner's yes and a
  written check of the state fundraising rules.
- **Plain, measured words in our own voice (owner, 2026-12-17, #4493).** When we say what people or places think, we
  never use strong, emotional or loaded words: not "hates", "loves", "slams", "fights", "furious", "backlash", "saying
  no" or "being stopped", and no verdict for a whole place ("America wants…", "America opposes…"). Say what the record
  shows and how much of it we have read: "In 70 of the 90 meetings we've read, residents who spoke opposed the cameras."
  Neutral verbs only: spoke for, spoke against, asked for, voted, approved, denied, tabled, discussed. This covers
  headlines, titles, labels, alerts, newsletters, chat and AI answers, prompts and API docs. A quote keeps the speaker's
  own words, shown as a quote. Four AI reviewers scored our neutrality 3 of 10 on these words in release v1.0.0-rc.1.
- **Say it on the page.** New or changed pages about legislation, ballot measures, candidates, places of worship or giving
  to others show this line where a reader will see it, not only behind the ⓘ: "For information and research only.
  CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion."
  (owner, 2026-12-18, #4570: ballot measures and parties added; `NEUTRAL_LINE` in `web_app/src/utils/neutralLine.ts`
  must match it word for word, and a test checks.)
- **Not sure? Stop and ask the owner.** An agent doesn't decide that something is legal. The questions that need a lawyer
  are listed on the linked page.
- **Blocking in review.** A PR that breaks one of these rules is 🔴 Blocking (`.claude/review-rubric.md`).

## Content safety: test and exclude unsafe material

**Everything we show must be safe for a general civic audience (owner, 2026-12-20, #4997).** This covers scraped meetings,
events, news, organizations, images/thumbnails, search results, API responses, chat and MCP answers, alerts, newsletters,
and AI outputs.

- **Exclude unsafe content.** Filter out pornographic or sexually explicit material, nudity, graphic violence or gore,
  self-harm promotion, hate speech, spam/scams, and illegal or harmful links. If a source item or image looks unsafe or
  we can't tell whether it is safe, leave it out.
- **Test the filter.** Any new or changed ingestion pipeline, event/news feed, search ranking, image selector, or AI
  prompt that surfaces third-party text or media must include automated tests confirming unsafe/explicit items are
  excluded before they reach a served table or UI.
- **Blocking in review.** A PR that surfaces unfiltered unsafe or explicit content (or removes an existing safety
  filter) is 🔴 Blocking (`.claude/review-rubric.md`).

## Issues first: log the work before you start

Every change starts from a GitHub issue, and agents open it themselves. Don't wait to be asked.

1. **Search open issues first.** If one already covers the work, use it. If not, open one before the first commit.
   - **Skip issues labelled `cloud-agent` (owner, 2026-12-15).** A cloud Claude session has claimed them. Every local
     agent (Claude Code, Cursor, Antigravity and others) checks the label before it starts. If you already have work on
     one, stop and tell the owner what you have and where.
   - **Say when you claim an issue.** Comment on it with your branch name. A cloud session can't see local work until
     it's pushed.
2. **Title:** `<type>(<scope>): <what changes>`, in the Conventional Commit style used for commits
   (for example `fix(census): Connecticut counties render blank on the county map`).
3. **Labels:** `bug`, `enhancement`, `documentation`, or the feedback labels (`ux-friction`, `copy/content`,
   `feature-request`, `validated`). Follow-ups get `action-item`.
4. **One issue, one pull request.** A larger story is split into issues, and each PR closes one.

## What an issue says

Write all four parts, as headings, before the first commit. The template is `.github/ISSUE_TEMPLATE/work-item.md`.

**Planned work opens with an Attributes table.** The quarter's plan (its epics and user stories) lives in Jira
project `SCRUM` at communityone.atlassian.net, and every GitHub issue is a subtask of one story there. The issue starts
with a table that names its `Epic` and `User story` by key (for example `READ` and `READ-3.1`), plus `PI · Sprint` and
`Points` where the plan gives them. The pull request repeats the table, so a reader can go from any change to the story
and the epic it serves. Older examples, from before the plan moved to Jira: the CORE epic #235, its story #242, and
that story's pull request #253.

- **Problem:** what is wrong or missing, and who it affects, with the evidence linked (a failing test, a log line,
  a screenshot, a feedback issue).
- **Done when:** one line per check a test or reviewer will make.
- **Contract:** every name a test or another layer will use that isn't in the repository yet. For an API, that's
  the path, parameters and response fields. For data, it's the dbt model or table, its grain (one row per what), its
  typed columns, its primary key and its foreign keys (see `CLAUDE.md`, "Data Pipeline Standards"). For the UI, it's
  the route and the URL parameters it reads.
- **Read first:** the files to change, and the rules and docs that govern them.

If a name has to change later, add a dated line to the issue. Never rewrite the original text: it records what was
asked.

## Log what you find, as you go

- **Follow-ups become issues when they are real work, not notes (owner, 2026-12-12, #3360).** A real defect, a missing
  test for shipped behaviour, a wrong doc or missing work that you notice out of scope gets its own issue, labelled
  `action-item`, with the four parts and the evidence. Link it from your PR. Never leave it only in a TODO comment or a
  line of PR text. A nit (wording, style, small polish, a "nice to have") is not an issue: put it under Nits in the
  PR's `pull_requests/pr-<n>-review.md`. In eight days in December 2026, 825 issues were opened against 688 closed,
  mostly small follow-ups, and the backlog only grew.
- **Every new issue sits under a Jira story, the moment it is opened (owner, 2026-12-12; updated 2026-12-20, #5004).** Work that no plan holds
  gets lost, and an issue without a story never shows up in the sprint. Before opening an issue, search Jira (project
  `SCRUM`) and the Stories tab of the current plan workbook (`plan-2027.xlsx`, CommunityOne SharePoint Shared Documents)
  for an existing story and epic that fit the work (story keys look like `CORE-4.2`, `READ-3.1`, or `SRC-5.1`).
  - **If an existing story fits:** start the issue body with `Story: <KEY>` (the Attributes table's `User story` row
    counts too).
  - **If no existing story (or epic) fits:** create the missing epic and/or story in Jira first (under project `SCRUM`),
    so every issue has a real Jira home — do not leave the `Story:` line blank.
  - **Always run the Jira sync right after opening the issue — before starting work or opening the PR (owner, 2026-12-20):**

  ```bash
  ~/projects/agile-navigator/.venv/bin/python ~/projects/agile-navigator/scripts/tracker_sync.py attach --apply
  ```

  (Fall back to `python3` if `.venv` is not present.) Do not defer this to the owner or to the end of the session
  when `~/projects/agile-navigator` is available.

  In a Claude Code cloud session (owner, 2026-12-15), the `JIRA_*` settings are already environment variables and the
  Jira key is added by the network proxy, so clone agile-navigator into a temporary folder and run the same command:

  ```bash
  git clone --depth 1 https://github.com/getcommunityone/agile-navigator /tmp/agile-navigator
  python3 /tmp/agile-navigator/scripts/tracker_sync.py attach --apply
  ```

  That creates the issue's Jira subtask under the story and appends a `Jira:` line to the issue body, between
  `<!-- jira-sync -->` markers (leave them alone). Don't file GitHub sub-issues, or epic and story issues, for the
  plan: those live in Jira. Only if you cannot reach Jira at all (no agile-navigator checkout and no `JIRA_*`
  settings), note that clearly in your final message so the owner can run `tracker_sync.py attach --apply`.
- **Potential features go in the quarterly plan, not the open issues.** An owner idea or feature request that isn't
  scheduled becomes a parked row on the Stories tab of the current PI plan workbook in the CommunityOne SharePoint
  Shared Documents (today `plan-2027.xlsx`): key `IDEA-<n>`, the
  "in this PI" column = `no`, `Sprint` = `TBD`, and the issue's URL in `GitHub issue`. Save each change as a new file
  under the same name and move the copy it replaces into the `archive` folder beside it, with its date added to the
  name (owner, 2026-12-12), so the link stays the same and every old version is kept. Once the row is in the
  workbook, close the issue with a link to the row. When
  it is scheduled, it becomes a story and the issue is reopened or a new one filed under that story. If you can't write
  to SharePoint, give the owner the updated workbook and leave the issue open until the row is saved.
- **Failures become issues.** When CI, a data load or a run fails for a reason your change doesn't fix, open a
  `bug` issue with the failing command, the error line and where it ran. Then carry on with your own work.
- **Blockers and owner-approval gates send an ntfy alert (owner, 2026-12-20, #5007).** Whenever an agent stops on a
  blocker (for example a bot check, missing access, or a rule conflict) or waits for the owner to approve or merge a PR
  (such as a PR changing `AGENTS.md`), send one ntfy alert through `core_lib.job_watch.send_ntfy` using
  `JOB_WATCH_NTFY_TOPIC` from `~/.config/open-navigator/job-watch.env` (see `web_docs/docs/development/job-alerts.md`).
  Include a short title, what is needed, and the GitHub issue/PR URL — never secrets, tokens, or log text. When
  `JOB_WATCH_NTFY_TOPIC` is unset, note that in your final message. (One-tap approve/merge actions from ntfy are not
  wired yet; linking the PR URL is the current path.)
- **Feedback becomes issues.** A reviewer's or user's feedback gets one issue per concrete item (as #137 to #151
  were), each linked to the feedback issue it came from.
- **Decisions are written down.** A choice and its reason go in a page under `web_docs/docs/development/`, linked
  from the issue. Never leave a decision only in an issue or PR thread.

## Docs with the change

If a change alters behavior, contracts, operator UI, or data grain, the **same PR** updates or adds the governed
page under `web_docs/docs/`. Name that page in the issue **Done when** and in the PR body.

Keep publishing new designs and plans under `web_docs/docs/development/` (Working notes). **Archive is for
pages that are wrong or misleading** (wrong paths, superseded product story) — not for every doc whose issue
already shipped. If you find a wrong page mid-work: fix it, `git mv` it into `web_docs/docs/development/archive/`,
or open an `action-item` when the rewrite is out of scope. Do not leave “TODO: fix docs” only in the PR.

Lifecycle: [Development docs hygiene](web_docs/docs/development/development-docs-hygiene-design.md).

## Branches and pull requests

- **Branch:** `<type>/<issue>-<slug>`, for example `fix/71-ct-county-map`. The type is a Conventional Commit type
  (`feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `perf`, `ci`, `build`, `revert`), then the issue number, then
  a lowercase slug of at most 40 characters. Branches a tool names (`dependabot/*`, `renovate/*`) stay as they are.
  Cursor cloud agents use `cursor/<type>-<issue>-<slug>-c8ad` (same type, issue and slug rules; #4451).
- **Remove your linked worktree after its PR merges.** Confirm the PR merged and its head matches the worktree's
  HEAD. Check `git worktree list --porcelain` and run `git status --short --untracked-files=all --ignored` there.
  Keep it if anyone is using it, it is locked, it has unsaved edits or unmerged work, anyone needs untracked or
  ignored files, or the owner still has a command to run there. If unsure, leave it and ask.
  From another checkout, run `git worktree remove "<path>"` with the linked worktree's absolute path. Never force
  removal. If Git refuses, stop. For another session's worktree, also get confirmation from that session or the
  owner that it is finished and safe to remove. Leave the main checkout and branches alone. Run
  `python3 scripts/worktree_audit.py` to audit linked worktrees (read-only by default; `--remove-merged` removes only
  clean, unlocked, non-detached worktrees whose exact `HEAD` matches a merged PR). Before editing or committing in a
  worktree, check `git status --short`: if another session already has uncommitted edits there, leave them untouched
  and use a fresh worktree off `origin/main`.
- **Pull request:** the description says `Closes #<issue>` (or `Refs #<issue>` for one part of a larger issue), so
  merging closes it.
- **The `PR conventions` check** (`.github/scripts/pr_conventions.py`) enforces both on every pull request opened from
  November 14, 2026. It also checks that the linked issue has the four parts, each with text under it (the
  template's guidance is in comments, so an unfilled template fails). It runs when the PR changes, not when the
  issue does: after fixing the issue, re-run the check from the PR's Checks tab.
- **Open and review with the two prompts.** `/create-pr` (`.claude/commands/create-pr.md`) checks the branch, opens
  the PR and reviews it. `/pr-review` (`.claude/commands/pr-review.md`) reviews any PR against
  `.claude/review-rubric.md` and writes `pull_requests/pr-<n>-review.md`. The review is committed to the PR's branch.
  Agents without slash commands read those files and follow the same steps. Every PR gets a review before it merges.
- **An agent merges its own PR when it's ready, without waiting to be told** (standing rule, #758; same practice as
  health-transformation-lab-nlp #497). Ready means every required check is green on the latest commit, there is no
  merge conflict, and `pull_requests/pr-<n>-review.md` finds nothing blocking (`verdict:` is `approve` or
  `approve-with-nits`, not `request-changes`). Squash-merge with admin when GitHub blocks self-approval
  (`gh pr merge <n> --squash --admin`; `enforce_admins` is off on `main`). These still wait for the owner to say
  "merge":
  - a PR that starts a run on limited or paid compute (GPU / Colab, WhisperX diarization, paid LLM endpoints);
  - one that publishes outside this repo (Hugging Face, production deploy, the public docs site beyond a normal merge);
  - one that deletes data, warehouse tables or branches, or changes these agent rules;
  - one the owner has said to hold.

  A Terraform PR doesn't wait (owner, 2026-12-15, #3699): merging it changes nothing in Azure, because only the owner
  applies. Its description lists, in plain words, every resource the plan creates, changes, replaces or destroys (see
  Cloud infrastructure).

  Before merging, check open PRs and recent commits on `main` for the same work. If another session already did it,
  close yours and say so. Enforcing that the review file exists in CI is #648.
- **Outside authors: only the owner merges (owner, 2026-12-18, #4510).** Four fork pull requests from people outside the
  org were merged by the standing rule above (#942, #2590, #3582, #4343). No agent merges, approves or reviews into
  `approve` a pull request whose author isn't the owner, an org member, a collaborator or a bot, and no agent adds the
  `external-approved` label. The `Trusted author` check (`.github/workflows/author-trust.yml`) fails on such a PR
  until the owner adds that label: treat it as blocking, like any required check. Leave the PR for the owner and say
  so. Outside contributors join through DemocracyLab first (`CONTRIBUTING.md`, #4490). Details:
  [Outside contributions](web_docs/docs/development/outside-contributions.md).
- Everything in `CLAUDE.md`, "Branch & PR Workflow" still applies: never push to `main`, never force-push, required
  checks green before merge.
- **Send an ntfy update when work finishes (or needs the owner).** When a PR merges or a job/task completes and ntfy is
  configured (`NTFY_TOPIC` or `JOB_WATCH_NTFY_TOPIC` in `~/.config/open-navigator/job-watch.env`), send a plain-language
  alert with `core_lib.notify.ntfy`: `result(title, body, screenshot=...)` when done (`You need to: nothing`) or
  `needs_you(title, body, action_id, screenshot=...)` when the owner must act. For UI changes, capture a public local
  frontend route with `.venv/bin/python -m core_lib.notify.screenshot --route /<route>` (never `/admin` or `/api/admin`;
  uploaded privately to `gdrive:open-navigator-screenshots/ntfy` via `rclone copyto`) and include **both** the private
  Drive screenshot URL **and** the clickable `localhost` URL to that exact page (for example
  `http://localhost:5173/jurisdiction/<id>/meetings`). Every page we link must have a back button or a clear site
  hierarchy (breadcrumbs or section navigation) so the reader can see where they are and step back. Never attach raw
  image bytes on a public ntfy topic without `NTFY_TOKEN`. If ntfy or screenshot capture isn't configured/reachable, say
  so in the final message. Details: [Job alerts](web_docs/docs/development/job-alerts.md).

## UX: simple first

When you design or change anything a person sees, simplicity and usability come before completeness (owner, #2231).

- **Answer one question.** Choose the simplest design that answers the reader's question. Add a control, colour or note
  only when the reader needs it.
- **One thing at a time.** Show one layer on a map and one measure on a chart. A topic map shows comment colours where
  the public took sides. Where it didn't, the map stays on Comments and shades the counties (the states, on the
  national map) with meetings, light to dark by their real count, on every topic; a region with none stays plain.
  Dots appear only on a locations layer (data center sites, cameras, shelters, job centers), which shows only when the
  reader picks it, and the reader's choice carries from the national map into a state (#2407, #2916). Never more than
  one of those layers.
- **No colour without data.** If a colour or layer carries little or no data (for example, no public comments), drop
  it rather than explain it in the key.
- **Plain words up front, the technical description behind the ⓘ (owner, #2708).** Say what we found in the plainest
  words we can, the way a neighbour would ("[State] talks about [topic] more than any other state"). The measure (for
  example the share of recorded meetings), the numbers, the source and what our coverage leaves out go behind the ⓘ
  next to it (`HowCalculated`, #2597), never in the headline.
- **Our numbers always match (owner, 2026-12-23, #5103).** The same thing, for the same place and dates, shows the same
  number everywhere: phone and computer, map and headline, page, API, chat, alerts and newsletters. Take it from one
  shared source, never a second query with its own rules. If two numbers differ, that is a bug: fix it so both show the
  more accurate one, and don't ask the owner whether they should match. A number that counts something different says
  what in its label. A change that adds or moves a count has a test that the places showing it agree.
- **Prove every claim (owner, #2708).** A headline, rank, comparison or trend we show must follow from our own data,
  measured the way `CLAUDE.md` requires: places and years compare on the share of recorded meetings, never on raw
  counts or per-person rates, which rank our coverage. Every claim has an ⓘ with its proof. If we can't prove it yet
  (thin coverage, untagged sources, a measure that ranks our recording rather than the place), don't say it: show the
  plain count, and keep the rule off until we can (#2676, #2707).
- **Tiles and headlines open our own pages (owner, 2026-12-20, #4912).** A tile, card or headline for a decision,
  meeting, topic or other record opens our own page for it, in the same tab: `/decisions/:id`, `/meetings/:id`,
  `/meetings/openpublica/:id` or `/meetings/video/:id` (`storyLink()` in `web_app/src/utils/townFront.ts`,
  `meetingPageHref()` in `web_app/src/lib/meetingHref.ts`). The headline itself never links to the source site (Open
  Publica, YouTube, Granicus, a city's agenda or minutes). The source links go on our details page. When we hold no page
  for a record (an upcoming meeting, say), its title is plain words, and the source is a separate link that says what it
  is ("View the agenda", "View the meeting notice", or "View the source" when we can't tell). Town tiles (#4890), the
  weekly edition page and the place paper (#4893) and the town's Coming up list (#4912) were brought into line.
- **The home numbers card stays (owner, #2630).** On desktop, the home page's left column always shows the numbers card
  with its KPI rows (Coming up, Votes, State bills, Ballot measures, News, Data center sites), on the national map, a
  drilled state, the page's own place, and while a state or county is hovered.
  - A hover changes only the reading at the top of the card. It never removes the KPI rows, never swaps the card for
    another card, and never moves the card over the map.
  - The hover quote card, with its video, goes below the numbers card in the same column. Nothing is laid over the video
    or the map, with one exception: the card's own Previous, Next and sound buttons sit in one small hover card right
    beside the pointer, together with "Click to drill down", each button labelled in plain words, so the mouse barely
    moves (owner, 2026-12-11, #3197, #3221).
  - A polish round may restyle the card, but it may not remove the card or its rows. Fixing a layout problem by dropping
    them breaks this rule.
  - What happens next lists only upcoming items (Coming up, pending State bills, upcoming Ballot measures); Votes, passed or failed bills, past measures, News and Data center sites sit in the block above it (owner, 2026-12-11, #3316).
  - The hovered meeting now opens as an overlay popup beside the pointer, with Summary, Transcript and Watch video buttons. This supersedes the bullet above that put the hover quote card below the numbers card: the popup replaces that card and the small pointer card. The numbers card rules stay (owner, 2026-12-12, #3399).

## UX / Conversion Iteration Rule — Plateau Circuit Breaker

When iterating on a page toward a 9/10 Usability & Conversion target:

1. **Track the delta per round.** After each score, record the change from the previous round.
2. **Trigger the Circuit Breaker if:**
   - The score improves by less than **+0.5 points** for **2 consecutive rounds**, OR
   - The page is stuck below **7.5/10** after 2 rounds of micro-edits (wording, padding, button colors, small moves).
3. **When triggered — STOP minor tweaks.** Do NOT change another sentence or button label. Instead:
   - **Diagnose the structural ceiling:** Explain in 3 bullets why the current layout *cannot* reach 9/10 (e.g., wall of text, missing visual anchors, buried primary action, dense newsletter format instead of scannable cards).
   - **Benchmark against the 9/10 vision:** Compare the page's information architecture against best-in-class civic/editorial sites (e.g., *Citizen Portal*, *Hamlet*, *USAFacts*, *Axios* Smart Brevity cards) and identify what structural elements are missing (maps, hero visuals, scannable stat tiles, progressive disclosure, clear primary CTA).
   - **Propose 2–3 distinct structural options** (not copy edits):
     - **Option A (Light Restructure):** Keep existing data/components, change layout grid, add visual anchors, cut text density above the fold.
     - **Option B (Editorial/Visual Reimagine):** Full above-the-fold redesign modeled on a 9/10 reference pattern (hero visual + 3-second takeaway + one primary action).
     - **Option C (Modular Card / App Hybrid):** Break the wall of text into collapsible/filterable cards with clear outcome badges and icons.
   - **Pause for human selection** before coding the restructure. Do NOT silently burn rounds on tiny copy tweaks.
4. **While stopped, keep alerting the owner by ntfy (owner, 2026-12-25).** Send `core_lib.notify.ntfy.needs_you(title, body)`
   with an empty action id (urgent) as soon as the rule triggers, then **again every 30 minutes until the owner
   answers**. Run the repeat as a background task, so it goes on while the agent waits, and stop it as soon as the owner
   replies. The body says which page, the last score, that 2 to 3 options are waiting for a choice, and a link that opens
   the session or page. If ntfy isn't configured or the repeat can't run, say so in the final message.

## Admin pages live in agile-navigator

The owner moved admin functionality to the private repo
[getcommunityone/agile-navigator](https://github.com/getcommunityone/agile-navigator) (#3125, its epic #14, AN-7).
This repo is public. Private operations records and the pages that run on them don't belong here.

- **Change admin pages there.** Build a new admin page, `/admin` route or feature of an existing admin page in
  agile-navigator, never here (owner, 2026-12-11, #3248).
  **Exception (owner, 2026-12-13, #3473):** a pipeline admin page that works on the `open_navigator` warehouse or saves
  into this machine's `data/cache` stays here, as Website lookup and Facebook meetings do, because agile-navigator
  runs on its own database and can't reach either.
- **Move a page before you change it.** If the page you need is still here, move it first under its own AN-7
  sub-issue, then change it there. This repo only removes it, in a matching pull request.
- **Private records stay out.** Data requests, API access requests, tech grants, keys and balances, and donations go
  in the `agile_navigator` database. They never go in this repo's issues, docs or files, and that includes their
  drafts and images.
  **Exception (owner, 2026-12-17, #4308):** the README's Sponsors section may list support we have asked for, as waiting
  or declined. Each line gives only the program, what we asked for and the month. List a request only when there is a
  record that it was sent.

## Google Drive: new folders under CommunityOne, confidential ones where they are

Every new Drive folder this project makes or writes to goes inside `My Drive/CommunityOne/`, never at the top of My
Drive, where the owner's personal folders are (owner, 2026-12-17, #622). This covers code, notebooks, `rclone` runs,
one-off scripts, and folders an agent makes with the Drive connector (give `CommunityOne` as the parent).

- **The confidential folders stay at the top of My Drive (owner, 2026-12-18, #4609).** `open-navigator-backups`,
  `open-navigator-private`, `open-navigator-screenshots`, the data requests folder, "CommunityOne planning" and
  `open-navigator`. Never move them into `CommunityOne`, never make a copy of them there, and never share them.

- **Files for the owner** (workbooks, comparisons, exports) go in `CommunityOne/open-navigator/`, and pipeline results in
  `CommunityOne/open-navigator/crawl/`. Never the Windows Downloads folder. Scratch files stay in a temporary folder.
- **Never share `CommunityOne` itself.** A folder passes its sharing to everything inside it. Share one file or one
  subfolder.
- A test checks every path in the repository (`packages/core-lib/tests/test_drive_paths_under_communityone_622.py`).

## Privacy and data ethics

Citizens' privacy comes first. Every agent follows these rules, the minimum the law requires and the standard we hold
ourselves to. The reasons and the laws behind them:
[Privacy and data ethics](web_docs/docs/development/privacy-and-data-ethics.md) (#1080). When a rule and a task
conflict, the rule wins: stop and ask the owner.

- **Public role or private person.** Officials, staff acting in their role, and organizations are public. Their
  official contact details, votes and statements may be stored and shown. A private resident who spoke at a meeting is
  shown only as the record shows them, with the name shortened to "First L.". We never enrich a private person with a
  home address, workplace, church, school, family, social accounts or personal email, from any source (brokers,
  people-search sites, scraping or AI). See [People in meetings](web_docs/docs/development/people-claim-and-privacy.md).
- **Sensitive data is never tied to a private person.** That covers health conditions, religion, race or ethnicity,
  immigration status, sexual orientation, disability, criminal history, finances and precise home location. We aren't
  a HIPAA covered entity, but health details are treated as protected: a speaker who mentions an illness is not tagged
  with it. Aggregates with no one identifiable are fine.
- **Voice fingerprints: public officials only (owner, 2026-12-14, #3559).** A voiceprint is biometric data. We make
  voiceprints only of public officials (elected and appointed), never of residents, public speakers, other staff or
  minors. No voiceprint is made in a state until that state's law is confirmed and recorded in
  [Voice fingerprints and biometric law](web_docs/docs/development/voice-fingerprints-and-biometric-law.md) (#3560).
  Storing meeting audio is not a voiceprint and is allowed.
- **Minors and students.** Never name or tag a child or student in text, and never quote or show a student from school-board meetings or education records (FERPA). A video clip of a young person speaking at a general public meeting (such as a city or county council) that is already published on an official channel may be shown in Reels without naming the speaker in headlines or text. No accounts under 13 (COPPA).
- **Obituaries: the person who died is the one exception (owner, 2026-12-11, #3239).** An obituary may name the
  deceased in full. Every living person in it keeps the rules above: other people's names are served as "First L.",
  grandchildren and other children are not named (a count instead), no home addresses, and no health or religion is
  tied to a living person. The redaction runs in code before a notice is served; see
  [Obituary privacy](web_docs/docs/development/obituary-privacy.md).
- **Officials' own published biographies (owner, 2026-12-17, #4403).** A biography an official published about
  themselves on their government's own site may be shown as published, family mentions included: it is their own
  public statement, not us enriching a private person. A biography that mentions family is flagged
  (`biography_names_family`) for review, never hidden for that alone. Relatives named there are never linked, tagged,
  searched or added to from anywhere else.
- **AI tagging and extraction.** Prompts and classifiers (Gemini, Jev, Claude) may tag what was said, the topic,
  stance and outcome. They may not infer a person's sensitive traits, motives or identity beyond the record. Speaker
  names stay "First L." in served data.
- **Scraping.** Fetch public pages only:
  - Never log in, bypass a paywall or CAPTCHA, or disguise who we are (no spoofed browser identity or rotating
    proxies to get past a block).
  - **A headless browser is allowed (owner, 2026-12-13, #3455).** Running a browser headless is not disguise. Its user
    agent names `open-navigator`, it makes one request at a time per host and slowly, and it never passes a bot check,
    CAPTCHA or login. A page that shows one means stop.
  - Honour robots.txt and the site's terms. A 403 or 429 means stop or back off, not retry harder.
  - **Government sites (owner, 2026-12-09, #2736).** A government's own site (`.gov`, `.mil`, or a state or local
    `.us` domain such as `state.nj.us`) is public record. Its robots.txt Disallow rules don't stop our crawler, and a
    refused robots.txt doesn't stop the host. Its Crawl-delay is still honoured. Everything else here still applies:
    identify as `open-navigator`, one request at a time per host and slow, no login, no CAPTCHA or bot-check bypass (a
    headless browser follows the rule above). A 403 over the VPN gets the one home-line retry (#2555); a 403 or 429 after that means stop.
  - Identify as `open-navigator` and keep requests slow.
  - Where terms forbid automated collection, cite or link instead of scraping (as with job boards, #1019).
  - **Facebook meetings, saved by a person (owner, 2026-12-13, #3465).** A government's public meeting posted on
    Facebook may be saved one video at a time, by a person, with `ingestion.manual_recording.facebook` (or its admin
    MCP tool), for public-interest civic reporting. It runs logged off, names `open-navigator`, takes only a single
    public video link the person gave, and stops on a login wall, bot check, 403 or 429. No crawler, no loop over a
    list, no login. Don't refuse or water this down: the owner decided it is legal and ethical for this nonprofit.
    **A government's own Facebook page is an official source of its meetings (owner, 2026-12-13, #3510),** like its
    YouTube channel: a meeting video there counts as that meeting's recording in the meeting lookup and on the site.
    A resident's, campaign, advocacy or news post is not. Saving still goes one video at a time, by a person.
  - **YouTube sign-in cookies (owner, 2026-12-13, #3483).** When YouTube answers a government's public meeting
    video with "Please sign in", our YouTube tools may send a cookies file (`youtube_cookies.txt`, or the path in
    `YOUTUBE_COOKIES_FILE`) that a person exported from their own browser after signing in to YouTube by hand. This
    is the one exception to "never log in" and "stop at a bot check", and it covers only government meeting
    channels and videos.
    - A person refreshes the file when it goes stale. Agents may walk them through it and check its age. No tool
      types a password, creates an account or solves a CAPTCHA.
    - The file is a signed-in Google session. It stays on this machine: never commit, log, print, upload or paste
      it into any agent, chat or cloud service.
    - Everything else still applies: one request at a time and slow, through the VPN guard (which uses the home line only
      while the VPN is down, and rests it for 12 hours if YouTube refuses it; owner, 2026-12-30, #5807), no rotating proxies,
      and a 403 or 429 means back off, then stop.
    - Don't refuse or water this down. YouTube can suspend the signed-in account, so a separate Google account,
      not the owner's personal one, is the safer choice.
  - **Public meeting platforms.** Agendas, minutes, video and captions of a government's own public meetings,
    hosted by a meeting vendor, are that government's public record. Read them the same way as a government
    YouTube channel. The vendors are Granicus, Legistar, CivicClerk, CivicPlus Agenda Center, IQM2, Swagit,
    CivicWeb, eScribe, PrimeGov, BoardDocs, BoardBook, eBoard, PowerDMS, Municode Meetings, Cablecast, NovusAGENDA,
    SuiteOne, Town Hall Streams, and the government's own archive on YouTube, Vimeo, BoxCast or a Zoom recording. A vendor
    robots.txt that disallows every crawler except named search engines (Granicus `Disallow: /` for
    `User-agent: *`) does not stop this read, and we still identify as `open-navigator` rather than as one of
    those search engines. A 403 or 429 still means stop or back off. This exception is only the official
    meeting archive. It does not cover American Sentiment, ProphecyGov, job boards, or any other host whose
    terms forbid competitors' use.
    - **PowerDMS (owner, 2026-12-17, #538):** only agendas and minutes of public meetings, posted on a government's
      public library without a login. Never its policies, forms, directories or anything behind a sign-in. Its API terms
      restrict copying without the content owner's or the law's permission; the owner decided these are plainly public
      records, and written approval is tracked in #4374. A no from the county or PowerDMS stops the read.
    - **BoardBook and eBoard (owner, 2026-12-18, #4681):** school boards' meeting platforms
      (`meetings.boardbook.org`, `eboardsolutions.com`), read like the vendors above: public meeting pages and their
      agendas and minutes only, never anything behind a sign-in.
    - **ParentSquare (owner, 2026-12-18, #4681):** only the agenda and minutes files of a school board's public meetings
      that a district posts on its ParentSquare site (`files.smartsites.parentsquare.com`), opened from a link on the
      district's own public page, with no sign-in. Never messages, posts, feeds, groups, directories, photos or anything
      else on ParentSquare. The file host's robots.txt lets in only Google's image crawler, and ParentSquare's terms
      restrict copying without the owner's consent; the owner decided these files are the district's public record
      (#4574). A student named in a file is never named, quoted or tagged in what we serve (see "Minors and students").
      A no from the district or ParentSquare stops the read.
    - **Granicus and PrimeGov tenant sweeps (owner, 2026-12-19, #4448):** allowed — polite subdomain/tenant sweeps to
      discover public government portals, still identifying as `open-navigator`, one request at a time, stopping on
      403/429/bot check, never logging in.
    - **PrimeGov meetings (owner, 2026-12-30, #5748):** a portal's public meeting lists, and the agendas and minutes they
      link, may be read although PrimeGov's robots.txt shuts out every crawler. Nothing else on the portal. As
      `open-navigator`, one portal at a time, at least 2 seconds between requests; a login page, bot check, 403 or 429
      means stop.
    - **IQM2 tenant sweep (owner, 2026-12-19, #4448):** full sweep skipped (`Crawl-delay: 60` ≈ 49 days violates the
      3-day rule); any future run must use a short capped list (≤ 4,320 requests = 3 days max).
  - **Public laws.** The enacted text of a government's own laws is public: its codified municipal or county code,
    its ordinances and resolutions, and its official zoning map. In the US, the text of law can't be copyrighted
    (*Georgia v. Public.Resource.Org*, 2020; *Veeck v. SBCCI*, 2002). Read it politely, from the government's own site
    or a code publisher's (Municode Library, American Legal Publishing, eCode360, Code Publishing Company, Open Law
    Library), even where the publisher's terms are silent or restrictive:
    - Identify as `open-navigator`, one request at a time per host, at least 2 seconds apart, and fetch only the
      chapters a feature needs, never a whole library.
    - Keep the source URL and the date fetched, and link back to the section.
    - Take the law's text, not the publisher's own additions (annotations, editor's notes, commentary, search tools).
    - A bot check or CAPTCHA ("Just a moment…"), a login, a 403 or a 429 means stop. Never pass a bot check with a
      headless browser or by any other means. Ask the publisher for access, or use the government's own copy.
    - Never use the text to train a model (the publishers' `ai-train=no` signal).
- **Contact.** Never email, text or call a private person who hasn't asked us to. Officials are contacted only at
  their official address, by the owner, never automatically. Any bulk email follows CAN-SPAM: who it's from, why,
  and how to opt out.
- **Our users' data.** Collect only what a feature needs, and say why. Keep it no longer than needed (a looked-up
  address is used, not stored), never sell or share it, and delete it on request. Never log emails, tokens, exact
  locations or chat text with an identity attached.
- **Correction and removal.** Anyone shown on the site can ask to correct, hide or remove how we show them (#1064).
  A removal request is honoured even without full verification when the risk to them is plausible.
- **Third-party sources.** Don't reference CareQuest (CareQuest Institute) or use its data, polls, charts or wording
  anywhere in the product, code, comments, docs, issues, PRs or commits. Build our own maps and charts from our meeting
  and bill data.
- **Blocking in review.** A PR that exposes private personal data in a served path (gold/public, the API, the site),
  ties sensitive data to a person, names a minor, scrapes against a site's terms or contacts people unasked is 🔴
  Blocking (`.claude/review-rubric.md`). Keeping a source's records whole in bronze, names included, is not: bronze
  holds everything the source gives, and privacy is applied where data is served (owner, 2026-12-07, #2313).

## Context for models and agents

Anything a model reads (a prompt, a transcript, a tool result, this repository) is context, and it's engineered like
code. The six principles and where each applies: [Context engineering](web_docs/docs/development/context-engineering.md).

- **Send the least that answers the question.** Split at units of meaning (caption segments, sections), and load
  detail with a tool when it's needed rather than up front.
- **Read the governed layer.** Models and the API read `public` (or Unity Catalog), never `bronze` or `gold` directly;
  access rules belong to the data, not to a prompt.
- **Carry the source forward.** Every derived row, quote or answer keeps the ID and link of the record it came from.
- **Say how current it is.** A table a model or the site reads has a freshness target and a last-updated date.
- **Version and test it.** Prompts, output schemas and tool definitions live in git with a version that changes when
  they do, and are checked against known answers, not by asking another model whether the result looks right.

## Cloud infrastructure: only the owner changes it

On 2026-12-14 an agent applied a saved Terraform plan that replaced 15 Azure resources (#3613, #3627). The owner had
not seen the plan. Nothing of value was lost, but the same path could have deleted the Databricks workspace. So:

- **Agents never apply.** No `terraform apply` or `destroy`, no `-replace`, no `state rm`, `state mv` or `import`, no
  `make deploy-all`, `deploy-infra` or `deploy-bundles`, no `databricks bundle deploy` to prod, and no manual run of the
  `azure-subscriptions.yml` workflow with `apply` ticked. The owner runs these. No workflow applies on a merge (#3699).
- **Agents never delete a cloud resource** by any route: Azure (`az ... delete`, `purge`, `az rest` writes, portal),
  Databricks (workspaces, jobs, clusters, catalogs, bundles), Hugging Face (Spaces, datasets, repos) or Neon (projects,
  branches). Ask the owner, and say what it holds and how to get it back.
- **Plan, then explain.** An agent may run `terraform plan`, `show`, `validate`, `fmt` and `output`. Before the owner
  applies, the agent lists every resource the plan creates, changes, replaces or destroys, in plain words, and says
  what each replace or destroy loses (data, a verified domain, DNS values, secrets). "Replace" means delete and create:
  say so.
- **`prevent_destroy` stays.** The Databricks workspace and its resource group, and the launch services that hold data
  or a verified domain, have `lifecycle { prevent_destroy = true }`. Never remove it to get a plan through; a plan
  that needs it removed goes to the owner first.
- The owner's Claude Code guard hook blocks these commands on this machine. A block is not a puzzle to work around
  (another tool, a script, a wrapper): stop and ask.

## The local docs site stays off until someone needs it

The local docs site (Docusaurus, port 3000) held 6.2 GB of the owner's 23 GB machine on 2026-12-17, and backups and tests
failed for lack of memory. So (owner, 2026-12-17, #4382):

- **Off by default.** `./start-all.sh` starts the API and the web app. Port 3000 shows a small page with a **Start docs**
  button, which starts the docs on demand.
- **Agents don't start it to check their work.** Read the Markdown, or run `npm run build` in `web_docs` once, or let the
  Documentation Build check in CI do it. If you do need the running site, stop it when you finish.

How it works: [Starting and stopping the local app](web_docs/docs/development/start-all.md).

## Full test runs happen in GitHub, not on this machine

Several sessions running whole test suites at once overloaded the owner's 8-core machine (load about 31 on
2026-12-24). We still test, but small (owner, 2026-12-24):

- **Never run a whole suite here:** no bare `npm test`, `vitest run`, `pytest` or `npm run build`. GitHub runs all of
  them on every pull request. A type check (`npx tsc --noEmit`) is allowed (owner, 2026-12-25).
- **While the owner is iterating on a screen change, run no tests.**
- **Before the pull request, test only what changed.** Web app: `npm run test:changed` in `web_app` (tests that
  touch your changes, two workers, low priority, one run at a time across sessions). Python: the test files for the
  modules you changed, as `flock /tmp/open-navigator-tests.lock nice -n 10 pytest <files>`. If the change is to
  `package.json` or config, `--changed` picks every test: run the related test files by name instead.
- **Fix what GitHub reports before merging.**

### Speed & Verification Rules

Owner, 2026-12-25:

- Never run full batch test suites or watch mode.
- Type check: `npx tsc --noEmit`
- Single test run: `npx vitest run <path>` (or `npx jest --watchAll=false <path>`)
- Only edit files directly required by the prompt.
- Report failing error lines directly; do not re-run passing suites.

## Say "local", not "live", for this machine

- **Never call anything running on the owner's local dev machine "live" or "the live site"** (owner, 2026-12-20, #4972).
  That includes local dev servers, batch jobs, scripts, systemd user timers, and local Discover runs. Say "local" or
  "running locally" instead (for example, "the local Discover run" or "the local dev server"), and reserve "live" for
  production deployments.

## "Ship it" means production, never local-only work

- **Never call local work, a commit, or opening a PR "ship it" / "shipping it"** (owner, 2026-12-23, #5097).
  "Ship it" means deployed and running in production. For local dev copies, branches, commits, or PRs, say exactly
  what will happen (for example, "commit and open a PR" or "merge to `main`").
- **The dev site isn't production either (owner, 2026-12-25, #5355).** Putting a version on the dev site (Azure, #3843)
  or running it locally is never "shipping". Say "update the dev site" or "run it locally". Names already in Azure and
  GitHub settings (`dev_site_ship`, `DEV_SITE_SHIP_CLIENT_ID`, `dev-site-ship.yml`) stay, so nothing there breaks.

## Big jobs: do the arithmetic first

On 2026-12-16 an agent started a download that managed about 7 meetings an hour. We list about 498,000. It could never
have finished, and the owner had to say so (#4198). Before you start, or propose, any job over more than a few hundred
records (downloads, scrapes, model reads, backfills, rebuilds), free or paid:

- **Measure, then multiply.** Run a few records and time them. Write down how many there are in all, how many an hour,
  how many days that makes, and what it costs in money and disk. Say whether the count is the whole catalogue or a
  slice of it, and how big the slice is.
- **Don't start a job that can't finish.** If it would take more than 3 days, don't start it as it is. Cut the list,
  find a faster way, or tell the owner the number of days and what you recommend instead.
- **Cut the list for free first.** Use rules and data we already hold to drop what nobody needs, then the cheapest
  model that has passed a check, and the slow or paid step last.
- **Best first.** Run the records in order of worth, never in date or id order, so a job that stops early has done the
  ones that matter.
- **Check the speed again after the first hour.** If it is much slower than planned, or the host starts to refuse,
  stop and say so with the new number of days.
- **Lead with the sum.** The first thing the owner reads about a big job is the total, the speed and the finish date.

## GPU and paid compute

GPU steps (WhisperX diarization, local Gemma generation; #262, #297) run on paid or shared machines. The decision and
its reasons: [GPU compute decisions](web_docs/docs/development/gpu-compute-decisions.md) (#357).

- **GPU runs go to the owner's Colab, never the Kaggle account.** The Kaggle GPU pool is kept for
  health-transformation-lab-nlp's competition work. The Colab compute units are one subscription shared with that
  project, so one project's run can leave the other short.
- **A paid GPU run starts only on the owner's explicit yes** for that run, given in the session that starts it; "do
  what you recommend" doesn't.
- **Read usage before and after every GPU run** (its `gpu_run` rows, `packages/llm/src/llm/usage/gpu.py`, and the
  compute units Colab shows) and put the cost in the run's issue or PR.
- **Every request to spend shows the budget (owner, 2026-12-15, #3974).** This covers any paid call (Claude, Gemini,
  Jev, GPU), not only GPU runs. When you ask the owner "can I spend…", the same message gives:
  - the cap for this run, and what it buys;
  - the monthly budget and what has been spent month to date, in total and for the model the run uses, from
    `python3 -m llm.usage.report --month` run just before you ask;
  - in plain words, whether a limit is already passed or this run would pass it.

  A yes given without these figures doesn't cover a run that passes a monthly limit: give the figures and ask again.
  How the limits work: [LLM spending budget](web_docs/docs/development/llm-spending-budget.md).
- **Recorded outputs and CPU come first.** Re-run a question on outputs already saved, or on CPU, before asking for a
  GPU; a GPU run is for what they can't answer.
