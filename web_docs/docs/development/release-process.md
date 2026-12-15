---
sidebar_label: release process
title: Release process
description: How Open Navigator numbers, tags, ships and patches releases, and how Jira releases tie to epics.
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
  (`deploy-huggingface.sh` writes them into the Space's `Dockerfile` ARG lines). A build that isn't from a tag shows
  what it is (`v1.0.0-12-gabc1234`). A local run shows `dev`. No made-up number.
- **Where you can see it:**
  - `GET /api/version` returns `{"version": "v1.0.0", "commit": "abc1234", "data_version": "..."}`
    (`api/version.py`, `api/routes/version.py`). `data_version` is the served data's hash from `api/data_version.py`,
    or `null` when it can't be read.
  - `/health` and `/api/health` report the same version.
  - The site footer shows a small `v1.0.0` linking to its GitHub Release (`web_app/src/components/releaseVersion.ts`).
    It shows nothing for `dev`, an untagged build, or no value.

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

| Command | What it does |
|---|---|
| `status` | Last tag, commits since it by type, and the deployed version read from `/api/version` |
| `notes vX.Y.Z [--since TAG] [--highlights FILE]` | Prints the release notes as markdown |
| `tag vX.Y.Z[-rc.N] [--apply]` | Refuses a dirty tree, a commit not on `main` or `release/*`, or red required CI on HEAD; then tags and pushes |
| `patch vX.Y.Z --pr N [--pr N] --issue N [--apply]` | Cherry-picks merged fixes onto `release/vX.Y` and opens the patch PR |
| `publish vX.Y.Z [--highlights FILE] [--apply]` | Creates the GitHub Release (a pre-release for an rc tag) |

Every command that changes something is a dry run unless `--apply` is given.

**What goes in the notes**
- **Highlights:** 3-5 plain-language lines the release captain writes, the way a neighbour would say it.
- **New** (`feat`), **Fixes** (`fix`), **Faster** (`perf`), and **Reverted** (`revert`) if any. Each line is the PR
  title with a link to the PR.
- `docs`, `chore`, `test`, `ci`, `build` and `refactor` are left out.
- The notes cover the commits since the previous final release. `v1.0.0` has none before it, so its notes need
  `--since <commit>` (for example the first commit of 2026-Q4), and its Highlights carry most of the story.
- **Data:** the `data_version` that `/api/version` shows when the site runs the tag being published. When it can't be
  read, the notes say "not recorded", never a guess.

GitHub Releases are the changelog. [Release history](release-history.md) points to them.

## Branches: main stays open, release branches only for releases

- Work keeps merging to main as it does today. A freeze never stops main.
- **Minor or major release:** tag a main commit that is green on CI. If that commit needs fixes before it ships, cut
  `release/vX.Y` from the tag first.
- **Patch:** used only when production needs a fix before the next sprint release. Otherwise the fix waits for the
  next minor. The steps:
  1. The fix merges to main as an ordinary `fix(...)` PR. Main always gets it first.
  2. `python -m hosting.release patch v1.0.1 --pr <n> [--pr <n>] --issue <n> --apply` does the rest:
     - It cuts `release/v1.0` from the latest `v1.0.x` tag if that branch doesn't exist.
     - It cherry-picks those PRs' squash commits with `git cherry-pick -x`, in the order they landed on main.
     - It opens a PR from `chore/<issue>-release-v1-0-1` into `release/v1.0`, with Refs to the release issue.
  3. CI must pass on that PR (`ci-build-test.yml` runs on `release/**`). Then rebase-merge it
     (`gh pr merge <n> --rebase`), so each cherry-pick keeps its own commit.
  4. Tag `v1.0.1` on `release/v1.0`, deploy that tag (owner yes), and publish.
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
  - ADM and AN epics are admin and agile-navigator work, not product, so they get no product version.
- **Stories:** a story's fix version follows its sprint. If a story moves sprint, its version moves with it.
- **Subtasks (GitHub issues)** inherit through their story. If a patch fixes an issue whose story shipped earlier, its
  subtask gets the patch version where Jira allows that.
- **No Release row in the issue or PR Attributes table.** The story already carries it, and a hand-copied row goes
  stale when a story moves sprint.
- **tracker_sync keeps all this in step** (agile-navigator `scripts/tracker_sync.py`, added in its own pull request).
  `tracker_sync.py releases --apply` creates the planned versions and sets epic and story fix versions from the
  sprints. `tracker_sync.py release vX.Y.Z --released --apply` marks a version released and links its GitHub Release.

## Release checklist

These steps wait for the owner's yes: every deploy, every data copy, and publishing the GitHub Release and the Jira
release for v1.0.0. After launch, one yes per release covers its deploy and its publish.

1. **Freeze:** pick a green main commit, tag it `vX.Y.Z-rc.N` (`python -m hosting.release tag vX.Y.Z-rc.N --apply`),
   cut `release/vX.Y`, and run the smoke test on the release candidate.
2. **Fixes after the freeze:** use the patch command (cherry-pick, then a new rc tag).
3. **Backup** (major releases, or a schema change): check free space on C: first, then run
   `make backup VERSION=vX.Y.Z`.
4. **Data copy** (owner yes): copy to Lakebase, then restart the site (#3551).
5. **Tag and deploy** (owner yes): tag `vX.Y.Z` on the commit being deployed, then run
   `deploy-huggingface.sh --ref vX.Y.Z`.
6. **Verify:** `/api/version` shows `vX.Y.Z` and the commit, the footer shows the version, and the smoke test passes.
7. **Publish** (owner yes for v1.0.0): `python -m hosting.release publish vX.Y.Z --apply` creates the GitHub Release,
   then run `tracker_sync.py release vX.Y.Z --released --apply`.
8. **Close** the `chore(release): vX.Y.Z` issue.

### v1.0.0 dates, matched to the launch plan

| Date | Step |
|---|---|
| Dec 15-17 | Releases on in Jira, versions and fix versions set; #3594 merged, so practice 1 deploys the version code |
| Dec 18 | Practice 1: tag `v1.0.0-rc.1`, data copy, deploy, check that `/api/version` reads rc.1 |
| Dec 23 | Practice 2: `v1.0.0-rc.2`, then undo it: redeploy rc.1, check `/api/version` flips back, and roll back the data |
| Dec 28 | Freeze: `v1.0.0-rc.3` on main, cut `release/v1.0`; launch blockers only, by cherry-pick |
| Dec 29 | Real deploy: tag `v1.0.0` on `release/v1.0`, back up, copy data, deploy, verify |
| Jan 1 | Launch: publish the GitHub Release v1.0.0 and mark Jira v1.0.0 released |

## For the owner to decide

- Protecting `release/*` in GitHub settings.
- The practice deploys on Dec 18 and Dec 23, and the real deploy and data copy on Dec 29.
- Publishing the GitHub Release and the Jira release v1.0.0 on Jan 1.
- **Default you can override:** one minor release per sprint. The alternative is one per quarter (PI): epics would then
  map one-to-one to a version, but every feature deploy inside a quarter would have no version of its own.
- A short "Releases" section in `CLAUDE.md` (release branches, patches by cherry-pick, no release labels) is left out
  of #3594 because agent-rule changes wait for the owner. Until then, this page is the rule.
