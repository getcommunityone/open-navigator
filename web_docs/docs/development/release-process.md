---
sidebar_label: release process
title: Release process
description: How CommunityOne Navigator numbers, tags, ships and patches releases, and how Jira releases tie to epics.
---

# Release process

Owner, 2026-12-14: tie Jira epics to releases, set up a versioning process, and ship v1 by 2027-01-01 (#3594).
This page is the decision. Simple first: the least ceremony that gives a clear v1 and a clean way to ship patches.

## One version for the product

- **One product version** covers what runs at communityone.com: the site, the API and the data copy behind them.
  The 11 `packages/*`, `web_app/package.json` and `web_docs/package.json` are internal and stay as they are.
  Nothing bumps them, and they are not the product version.
- **Semantic versioning, `vMAJOR.MINOR.PATCH`:**

  | Part | When | Example |
  |---|---|---|
  | MAJOR | Launch, or a break for API users | `v1.0.0` launch, 2027-01-01 |
  | MINOR | A sprint release: main at the end of a sprint, new stories included | `v1.1.0` = 2027-Q1 S1 |
  | PATCH | Fixes only, already merged to main, cherry-picked onto the release branch | `v1.0.1` |
  | Pre-release | Practice deploys before a release | `v1.0.0-rc.1` |

- **The git tag is the single source of truth.** No VERSION file and no bump commits. The deploy reads the version
  from the tag it ships (`git describe --tags --always`) and bakes it into the build as `APP_VERSION` and `APP_COMMIT`
  (`deploy-huggingface.sh` writes them into the Space's `Dockerfile` ARG lines; `Dockerfile.app` takes them as
  `--build-arg APP_VERSION=... --build-arg APP_COMMIT=...`). A build that isn't from a tag shows
  what it is (`v1.0.0-12-gabc1234`). A local run shows `dev`. No made-up number.
- **Where you can see it:**
  - `GET /api/version` returns `{"version": "v1.0.0", "commit": "abc1234", "data_version": "..."}`
    (`api/version.py`, `api/routes/version.py`). `data_version` is the served data's hash from `api/data_version.py`,
    or `null` when it can't be read.
  - `/health` and `/api/health` report the same version.
  - The site footer shows a small `v1.0.0` linking to its GitHub Release (`web_app/src/components/releaseVersion.ts`).
    A release candidate (`v1.0.0-rc.3`) links to this page instead, because its GitHub pre-release may not be
    published. It shows nothing for `dev`, an untagged build, or no value.

## Tags and release notes: a small release command, not release-please

We use `python -m hosting.release` (`packages/hosting/src/hosting/release.py`). Why not the alternatives:

- **release-please** releases when its release PR merges. Our release is a deploy decision the owner approves, tied to
  the freeze.
  - At 30-70 merges a day its release PR is rebuilt all day.
  - It wants a CHANGELOG and version files committed to main, which means an extra PR and review every release.
  - Patch releases off a release branch need extra setup per branch.
  - In a monorepo it invites per-package versions.
- **Manual tagging** forgets steps (CI green, notes, Jira) and gives uneven notes.
- **The small command** reuses what we already have: squash merges give one Conventional Commit per PR on main, so
  notes are a grouped `git log` between two tags. No new service.

Each command runs as `python -m hosting.release <command>`; `--help` on any of them shows these options.

| Command | What it does |
|---|---|
| `status [--api-url URL]` | Last tag, commits since it by type, and the deployed version read from `/api/version` |
| `notes vX.Y.Z [--since TAG] [--to REF] [--highlights FILE] [--api-url URL]` | Prints the release notes as markdown |
| `tag vX.Y.Z[-rc.N] [--ref REF] [--apply]` | Tags `REF` (default `HEAD`) and pushes the tag. Refuses an existing tag, an rc that comes too late, a dirty tree (for `HEAD`), red required CI, or a commit off the branch the tag belongs on (below) |
| `freeze vX.Y.0-rc.N [--commit REF] [--apply]` | The freeze: tags a green main commit (default `origin/main`) as the release candidate and cuts `release/vX.Y` from it, in one push |
| `patch TAG --pr N [--pr N] --issue N [--apply]` | Cherry-picks fixes already merged to main onto `release/vX.Y` and opens the PR into it. `TAG` is the next rc (`v1.0.0-rc.4`) or the final (`v1.0.0`) after a freeze, or a patch release (`v1.0.1`) after launch |
| `publish vX.Y.Z[-rc.N] [--since TAG] [--highlights FILE] [--api-url URL] [--apply]` | Creates the GitHub Release (a pre-release for an rc tag) |

Every command that changes something is a dry run unless `--apply` is given.

**Which branch a tag belongs on.** `vX.Y.0` and its release candidates go on main until `freeze` cuts `release/vX.Y`.
From then on they go on `release/vX.Y`, and so does every patch `vX.Y.Z` with Z above 0. `tag` refuses anything else.

**What goes in the notes**
- **Highlights:** 3-5 plain-language lines the release captain writes, the way a neighbour would say it.
- **New** (`feat`), **Fixes** (`fix`), **Faster** (`perf`), and **Reverted** (`revert`) if any. Each line is the PR
  title with a link to the PR.
- `docs`, `chore`, `test`, `ci`, `build` and `refactor` are left out.
- The notes cover the commits since the previous final release. `--since` is exclusive: the commit it names is left
  out. `v1.0.0` has no release before it, so its notes need `--since <commit>`, for example the last commit before
  2026-Q4 (or `<first 2026-Q4 sha>^`), and its Highlights carry most of the story.
- A fix that already shipped in a patch or a post-freeze release candidate reached the release branch as a
  cherry-pick with a new sha. The next release's notes leave it out: `notes` drops a commit whose patch matches one
  in the previous release (`git log --cherry-pick`) or that a pick there names in its
  `(cherry picked from commit <sha>)` line.
- **Data:** the `data_version` that `/api/version` shows when the site runs the tag being published. When it can't be
  read, the notes say "not recorded", never a guess.

GitHub Releases are the changelog. [Release history](release-history.md) points to them.

## Branches: main stays open, release branches only for releases

- Work keeps merging to main as it does today. A freeze never stops main.
- **Minor or major release, no fixes needed:** tag a main commit that is green on CI
  (`python -m hosting.release tag v1.1.0 --ref <sha> --apply`).
- **Minor or major release with a freeze** (v1.0.0 does this):
  1. `python -m hosting.release freeze v1.0.0-rc.3 --commit <sha> --apply` tags the green main commit `v1.0.0-rc.3`
     and cuts `release/v1.0` from it. Without `--commit` it freezes `origin/main`.
  2. A blocker found after the freeze is fixed on main first, as an ordinary `fix(...)` PR. Then
     `python -m hosting.release patch v1.0.0-rc.4 --pr <n> [--pr <n>] --issue <n> --apply` cherry-picks it onto
     `release/v1.0` and opens the PR (the steps under Patch below).
  3. Once that PR merges, `python -m hosting.release tag v1.0.0-rc.4 --ref origin/release/v1.0 --apply` tags the
     release branch, and the new candidate is deployed and checked.
  4. The release itself: `python -m hosting.release tag v1.0.0 --ref origin/release/v1.0 --apply`.
- **Patch:** used only when production needs a fix before the next sprint release. Otherwise the fix waits for the
  next minor. The steps:
  1. The fix merges to main as an ordinary `fix(...)` PR. Main always gets it first.
  2. `python -m hosting.release patch v1.0.1 --pr <n> [--pr <n>] --issue <n> --apply` does the rest:
     - It cuts `release/v1.0` from the latest `v1.0.x` tag if that branch doesn't exist. It never cuts a branch for a
       release candidate: `freeze` does that.
     - It refuses a PR that is not merged into main. It skips, with a warning, a PR already on the release branch,
       including one carried there earlier as a cherry-pick (matched by its `-x` line or its patch), and refuses
       when every PR is already there.
     - If a pick conflicts (the fix needs an earlier change from main), it pushes nothing and removes its temporary
       worktree and branch. Add the earlier PR with `--pr`, or pick by hand onto a branch off `origin/release/vX.Y`.
     - It cherry-picks those PRs' squash commits with `git cherry-pick -x`, in the order they landed on main.
     - It opens a PR from `chore/<issue>-release-v1-0-1` into `release/v1.0` (for an rc,
       `chore/<issue>-release-v1-0-0-rc-4`), with Refs to the release issue.
  3. CI must pass on that PR (`ci-build-test.yml` runs on `release/**`). Then rebase-merge it
     (`gh pr merge <n> --rebase`), so each cherry-pick keeps its own commit.
  4. `python -m hosting.release tag v1.0.1 --ref origin/release/v1.0 --apply`, deploy that tag (owner yes), and
     publish.
- `release/*` branches are protected: no force-push, no deletion, and the required CI checks must pass. Turning that
  on in GitHub settings waits for the owner.
- **Rollback:** redeploy the previous tag (`deploy-huggingface.sh --ref v1.0.0`). For the data, follow
  [Lakebase production](../deployment/lakebase-production.md).

## Labels: none for releases

- **No `release:*` labels and no GitHub milestones.** Jira's fix version is the plan, and the git tag is what
  actually shipped. A label would repeat one of them and drift.
- **Patches are picked by PR number** in the patch command and listed in the release issue. That needs no label.
- **One tracking issue per release,** titled `chore(release): vX.Y.Z`. Its Done when section is the checklist below.

## Jira: one release per product release, epics tied to it

- **Releases is turned on** in project SCRUM, and fix versions are named like the tag: `v1.0.0`.
- **One Jira version per release:**
  - `v1.0.0`: "Launch: Data Stories and My Places", start 2026-10-01, release 2027-01-01. It covers all 2026-Q4 work.
  - After that, one version per sprint, released on the sprint's last day: `v1.1.0` is 2027-Q1 S1, and so on up to
    `v1.6.0` for S6.
  - Patch versions (`v1.0.1`) are created when a patch is cut, and marked released when it ships.
- **Epics:** each epic's fix version is the release that closes its PI.
  - The 2026-Q4 product epics get `v1.0.0`.
  - The 2027-Q1 epics get `v1.6.0`, "2027-Q1 complete".
  - ADM, AN and SOC epics are admin, agile-navigator and SOC 2 work, not product, so they get no product version
    (`tracker_sync.py releases` skips them).
- **Stories:** a story's fix version follows its sprint. If a story moves sprint, its version moves with it.
- **Subtasks (GitHub issues)** inherit through their story. If a patch fixes an issue whose story shipped earlier, its
  subtask gets the patch version where Jira allows that.
- **No Release row in the issue or PR Attributes table.** The story already carries it, and a hand-copied row goes
  stale when a story moves sprint.
- **tracker_sync keeps all this in step** (agile-navigator `scripts/tracker_sync.py`, run from that checkout as
  `Backend/venv/bin/python scripts/tracker_sync.py ...`; every command is a dry run without `--apply`):
  - `tracker_sync.py release --version v1.0.0 --date 2027-01-01 --start 2026-10-01 --description "Launch: Data Stories and My Places" --epics SCRUM-68,SCRUM-69 --apply`
    creates a version if it's missing and adds it to the listed epics (agile-navigator #29; v1.0.0 exists already,
    on SCRUM-68..75).
  - `tracker_sync.py releases --apply` creates the sprint versions (`v1.1.0`..`v1.6.0` from the 2027-Q1 sprints) and
    sets epic and story fix versions from the sprints (agile-navigator #33).
  - `tracker_sync.py release --version vX.Y.Z --released --github-url <GitHub Release URL> --apply` marks a version
    released and links its GitHub Release (agile-navigator #33).

## Sign off locally before anything goes live

Owner, 2026-12-17 (#4345): a release is signed off on a local copy, and other AI models review the site map and
screenshots, before it goes to communityone.com. The steps, in order:

1. **Pick the commit.** Use a commit on main whose required checks are green. The sign-off is for that commit only.
2. **Run that commit locally** and make the review pack:

   ```bash
   node web_app/scripts/release-review-pack.mjs --base http://127.0.0.1:5173 --out <folder> --label v1.0.0-rc.1
   ```

   It opens the main pages signed out, on a desktop and a phone size, and writes `release-review.pdf` (labelled
   screenshots), `images/`, `site-map.md`, `prompt.txt` and `checks.json`. It lists each page with a failed request, a
   script error, a "not found" page or sideways scrolling, and exits with code 1 if there are any.
3. **Fix or explain** every page it lists, then make the pack again.
4. **Other AI models review it.** The owner gives at least two models from different companies the same three files
   (`release-review.pdf`, `site-map.md`, `prompt.txt`) and pastes their answers back. An agent never uploads the pack.
5. **Check each finding against the running site.** Models reading pictures make mistakes, so a finding counts once it is
   seen on the site or in the data. Then:

   | Finding | What happens |
   |---|---|
   | Blocker: wrong or misleading information, a broken or empty page, private information shown, a side taken, unreadable text | Fixed before the release, and steps 1 to 3 run again |
   | Should fix | An issue, fixed now or in the next release, as the owner decides |
   | Nice to have | Listed under Nits in the release issue |
   | Wrong | Noted as wrong, with the reason |

6. **The owner signs off** by name, in the release issue: the commit, the date, and any known problem they accept.

Sign-off covers the website. The data copy and the deploy still wait for the owner's yes (below), and the data goes first
when the new code needs tables the live database doesn't have.

## Release checklist

These steps wait for the owner's yes: every deploy, every data copy, and publishing the GitHub Release and the Jira
release for v1.0.0. After launch, one yes per release covers its deploy and its publish.

0. **Sign off locally** (above).
1. **Freeze:** pick a green main commit and run `python -m hosting.release freeze vX.Y.0-rc.N --commit <sha> --apply`.
   It tags the commit and cuts `release/vX.Y` from it. Deploy the candidate (owner yes) and run the smoke test.
2. **Fixes after the freeze:** each fix merges to main first. Then
   `python -m hosting.release patch vX.Y.0-rc.<N+1> --pr <n> --issue <n> --apply`, rebase-merge the PR it opens
   into `release/vX.Y`, and tag it with
   `python -m hosting.release tag vX.Y.0-rc.<N+1> --ref origin/release/vX.Y --apply`.
3. **Backup** (major releases, or a schema change): check free space on C: first, then run
   `make backup VERSION=vX.Y.Z`.
4. **Data copy** (owner yes): copy to Lakebase, then restart the site (#3551).
5. **Tag and deploy** (owner yes): `python -m hosting.release tag vX.Y.Z --ref origin/release/vX.Y --apply` (no
   freeze: `--ref <main sha>`), then run `deploy-huggingface.sh --ref vX.Y.Z`.
6. **Verify:** `/api/version` shows `vX.Y.Z` and the commit, the footer shows the version, and the smoke test passes.
7. **Publish** (owner yes for v1.0.0): `python -m hosting.release publish vX.Y.Z --apply` creates the GitHub Release,
   then run `tracker_sync.py release --version vX.Y.Z --released --github-url https://github.com/getcommunityone/open-navigator/releases/tag/vX.Y.Z --apply`.
8. **Close** the `chore(release): vX.Y.Z` issue.

### v1.0.0 dates, matched to the launch plan

| Date | Step |
|---|---|
| Dec 15-17 | Releases on in Jira, versions and fix versions set; #3594 merged, so practice 1 deploys the version code |
| Dec 18 | Practice 1: tag `v1.0.0-rc.1`, data copy, deploy, check that `/api/version` reads rc.1 |
| Dec 23 | Practice 2: `v1.0.0-rc.2`, then undo it: redeploy rc.1, check `/api/version` flips back, and roll back the data |
| Dec 28 | Freeze: `freeze v1.0.0-rc.3` on main cuts `release/v1.0`; launch blockers only, by `patch v1.0.0-rc.4` and so on |
| Dec 29 | Real deploy: `tag v1.0.0 --ref origin/release/v1.0`, back up, copy data, deploy, verify |
| Jan 1 | Launch: publish the GitHub Release v1.0.0 and mark Jira v1.0.0 released |

### Freeze day, command by command

From a clean checkout of open-navigator. Each command first runs without `--apply` (a dry run that says what it
would do); add `--apply` once the output is right.

```bash
git fetch origin --tags
python -m hosting.release status
# 1. Freeze the green main commit: tags v1.0.0-rc.3 and cuts release/v1.0 from it, in one push.
python -m hosting.release freeze v1.0.0-rc.3 --commit <green main sha>
python -m hosting.release freeze v1.0.0-rc.3 --commit <green main sha> --apply
# 2. Deploy the candidate (owner yes) and smoke-test it; /api/version reads v1.0.0-rc.3.
packages/hosting/scripts/huggingface/deploy-huggingface.sh --ref v1.0.0-rc.3
# 3. For each launch blocker: fix it on main first, then carry it over as the next candidate.
python -m hosting.release patch v1.0.0-rc.4 --pr <fix PR> --issue <release issue> --apply
gh pr merge <patch PR> --rebase        # once its CI is green
python -m hosting.release tag v1.0.0-rc.4 --ref origin/release/v1.0 --apply
packages/hosting/scripts/huggingface/deploy-huggingface.sh --ref v1.0.0-rc.4
# 4. Dec 29, the real release (owner yes): tag the release branch and deploy that tag.
python -m hosting.release tag v1.0.0 --ref origin/release/v1.0 --apply
packages/hosting/scripts/huggingface/deploy-huggingface.sh --ref v1.0.0
# 5. Jan 1 (owner yes): the GitHub Release, then the Jira release.
python -m hosting.release publish v1.0.0 --since <last commit before 2026-Q4> --highlights highlights.md --apply
```

Then, from the agile-navigator checkout, mark the Jira release released and link its GitHub Release
(`tracker_sync.py release --version vX.Y.Z --released --github-url <GitHub Release URL> --apply`):

```bash
Backend/venv/bin/python scripts/tracker_sync.py release --version v1.0.0 --released \
  --github-url https://github.com/getcommunityone/open-navigator/releases/tag/v1.0.0 --apply
```

## For the owner to decide

- Protecting `release/*` in GitHub settings.
- The practice deploys on Dec 18 and Dec 23, and the real deploy and data copy on Dec 29.
- Publishing the GitHub Release and the Jira release v1.0.0 on Jan 1.
- **Default you can override:** one minor release per sprint. The alternative is one per quarter (PI): epics would then
  map one-to-one to a version, but every feature deploy inside a quarter would have no version of its own.
- A short "Releases" section in `CLAUDE.md` (release branches, patches by cherry-pick, no release labels) is left out
  of #3594 because agent-rule changes wait for the owner. Until then, this page is the rule.
