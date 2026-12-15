"""Tag, note, patch and publish a product release (#3594, web_docs/docs/development/release-process.md).

One product version covers what runs at communityone.com, and the git tag (``vMAJOR.MINOR.PATCH[-rc.N]``) is its single
source of truth. Squash merges leave one Conventional Commit per PR on main, so the release notes are a grouped
``git log`` between two tags.

Every command that changes something is a dry run unless ``--apply`` is given, and the release checklist says which
steps wait for the owner's yes (the v1.0.0 tag and its GitHub Release among them).

  python -m hosting.release status
  python -m hosting.release notes v1.1.0 [--since v1.0.0] [--highlights FILE]
  python -m hosting.release tag v1.0.0-rc.1 [--apply]
  python -m hosting.release patch v1.0.1 --pr 3601 [--pr 3610] --issue 3620 [--apply]
  python -m hosting.release publish v1.0.0 [--highlights FILE] [--apply]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

REPO = "getcommunityone/open-navigator"
PROD_URL = "https://www.communityone.com"
USER_AGENT = "open-navigator-release"
TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)(?:-rc\.(\d+))?$")
#: Required CI checks (CLAUDE.md, Branch & PR Workflow), matched as name prefixes of the check runs.
REQUIRED_CHECKS = ("Frontend Build", "Documentation Build", "Backend Tests", "API Types")
#: Commit types that make the notes, in order; docs, chore, test, ci, build and refactor are left out.
SECTIONS = (("feat", "New"), ("fix", "Fixes"), ("perf", "Faster"), ("revert", "Reverted"))
SUBJECT_RE = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]*)\))?(?P<bang>!)?:\s*(?P<desc>.+)$")
PR_RE = re.compile(r"\s*\(#(\d+)\)\s*$")


class ReleaseError(RuntimeError):
    """A guard refused, or git or gh failed."""


@dataclass(frozen=True)
class Version:
    major: int
    minor: int
    patch: int
    rc: int | None = None

    @classmethod
    def parse(cls, tag: str) -> Version:
        m = TAG_RE.match(tag.strip())
        if not m:
            raise ReleaseError(f"{tag!r} is not a release tag (vMAJOR.MINOR.PATCH or vMAJOR.MINOR.PATCH-rc.N)")
        rc = m.group(4)
        return cls(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(rc) if rc is not None else None)

    @property
    def is_rc(self) -> bool:
        return self.rc is not None

    @property
    def sort_key(self) -> tuple[int, int, int, float]:
        # A release candidate sorts before its release: v1.0.0-rc.3 < v1.0.0.
        return (self.major, self.minor, self.patch, self.rc if self.rc is not None else float("inf"))

    @property
    def release_branch(self) -> str:
        return f"release/v{self.major}.{self.minor}"

    def __str__(self) -> str:
        base = f"v{self.major}.{self.minor}.{self.patch}"
        return f"{base}-rc.{self.rc}" if self.rc is not None else base


def previous_release(tags: list[str], target: str) -> str | None:
    """The highest final release (no -rc) below ``target``'s release; None when there is none."""
    t = Version.parse(target)
    floor = (t.major, t.minor, t.patch)
    finals = []
    for tag in tags:
        try:
            v = Version.parse(tag)
        except ReleaseError:
            continue
        if not v.is_rc and (v.major, v.minor, v.patch) < floor:
            finals.append(v)
    return str(max(finals, key=lambda v: v.sort_key)) if finals else None


def latest_patch_tag(tags: list[str], major: int, minor: int) -> str | None:
    """The highest final ``vMAJOR.MINOR.x`` tag, where a new release branch is cut from."""
    vs = []
    for tag in tags:
        try:
            v = Version.parse(tag)
        except ReleaseError:
            continue
        if not v.is_rc and (v.major, v.minor) == (major, minor):
            vs.append(v)
    return str(max(vs, key=lambda v: v.sort_key)) if vs else None


def group_commits(subjects: list[str]) -> dict[str, list[str]]:
    """Commit subjects grouped into the notes' sections, one markdown line each, oldest first."""
    out: dict[str, list[str]] = {title: [] for _, title in SECTIONS}
    titles = dict(SECTIONS)
    for subject in subjects:
        m = SUBJECT_RE.match(subject.strip())
        if not m or m.group("type") not in titles:
            continue
        desc = m.group("desc")
        pr = PR_RE.search(desc)
        if pr:
            desc = desc[: pr.start()].rstrip()
        scope = m.group("scope")
        line = f"- {scope}: {desc}" if scope else f"- {desc}"
        if m.group("bang"):
            line += " (breaking)"
        if pr:
            line += f" ([#{pr.group(1)}](https://github.com/{REPO}/pull/{pr.group(1)}))"
        out[titles[m.group("type")]].append(line)
    return out


def render_notes(
    tag: str,
    subjects: list[str],
    *,
    since: str | None,
    highlights: str | None = None,
    data_version: str | None = None,
    data_date: str | None = None,
) -> str:
    """The release notes as markdown. A section with no commits is left out; missing data says so, nothing made up."""
    lines = [f"# {tag}", ""]
    if since:
        lines += [f"Changes since {since}.", ""]
    if highlights and highlights.strip():
        lines += ["## Highlights", "", highlights.strip(), ""]
    for title, items in group_commits(subjects).items():
        if items:
            lines += [f"## {title}", "", *items, ""]
    lines += ["## Data", ""]
    if data_version or data_date:
        parts = []
        if data_date:
            parts.append(f"copy of {data_date}")
        if data_version:
            parts.append(f"data_version `{data_version}`")
        lines.append("Data: " + ", ".join(parts) + ".")
    else:
        lines.append("Data: not recorded for this release.")
    return "\n".join(lines).rstrip() + "\n"


def checks_green(check_runs: list[dict]) -> tuple[bool, list[str]]:
    """Whether every required check ran and passed. Returns (ok, problems)."""
    problems = []
    for required in REQUIRED_CHECKS:
        runs = [r for r in check_runs if str(r.get("name", "")).startswith(required)]
        if not runs:
            problems.append(f"{required}: no run")
        elif any(r.get("status") != "completed" for r in runs):
            problems.append(f"{required}: still running")
        elif any(r.get("conclusion") not in ("success", "skipped", "neutral") for r in runs):
            problems.append(f"{required}: {', '.join(str(r.get('conclusion')) for r in runs)}")
    return (not problems, problems)


# --- git, gh and the API ---------------------------------------------------------------------------------------------


def _run(argv: list[str], cwd: Path | None = None) -> str:
    p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise ReleaseError(f"{' '.join(argv)} failed: {p.stderr.strip() or p.stdout.strip()}")
    return p.stdout.strip()


def git(*args: str, cwd: Path | None = None) -> str:
    return _run(["git", *args], cwd)


def gh(*args: str) -> str:
    return _run(["gh", *args])


def tags() -> list[str]:
    return git("tag", "--list", "v*").splitlines()


def subjects_between(since: str, to: str) -> list[str]:
    out = git("log", "--reverse", "--no-merges", "--format=%s", f"{since}..{to}")
    return [s for s in out.splitlines() if s.strip()]


def deployed_version(api_url: str) -> dict | None:
    """``GET /api/version`` on the given site, or None when it can't be read."""
    req = urllib.request.Request(f"{api_url.rstrip('/')}/api/version", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:  # a fixed https site, or one the operator gave
            return json.loads(r.read().decode())
    except Exception as e:  # noqa: BLE001 — any failure means "not known"
        logger.warning("Could not read {}/api/version: {}", api_url, e)
        return None


def notes_for(tag: str, since: str | None, to: str | None, highlights_file: str | None, api_url: str | None) -> str:
    since = since or previous_release(tags(), tag)
    if not since:
        raise ReleaseError(f"no release before {tag} to compare with; pass --since <tag or commit>")
    to = to or (tag if tag in tags() else "HEAD")
    highlights = Path(highlights_file).read_text() if highlights_file else None
    live = deployed_version(api_url) if api_url else None
    data_version = live.get("data_version") if live and live.get("version") == tag else None
    return render_notes(tag, subjects_between(since, to), since=since, highlights=highlights, data_version=data_version)


# --- commands --------------------------------------------------------------------------------------------------------


def cmd_status(args: argparse.Namespace) -> int:
    last = git("describe", "--tags", "--abbrev=0", "--match", "v*", "HEAD") if tags() else None
    logger.info("Last release tag: {}", last or "none yet")
    if last:
        grouped = group_commits(subjects_between(last, "HEAD"))
        for title, items in grouped.items():
            logger.info("  {} since {}: {}", title, last, len(items))
    live = deployed_version(args.api_url)
    logger.info("Deployed at {}: {}", args.api_url, live if live else "not known")
    return 0


def cmd_notes(args: argparse.Namespace) -> int:
    Version.parse(args.tag)
    print(notes_for(args.tag, args.since, args.to, args.highlights, args.api_url))
    return 0


def cmd_tag(args: argparse.Namespace) -> int:
    v = Version.parse(args.tag)
    if str(v) in tags():
        raise ReleaseError(f"{v} already exists")
    if git("status", "--porcelain"):
        raise ReleaseError("the work tree has uncommitted changes")
    git("fetch", "-q", "origin")
    sha = git("rev-parse", "HEAD")
    branches = git("branch", "-r", "--contains", sha, "--format=%(refname:short)").split()
    if not any(b == "origin/main" or b.startswith("origin/release/") for b in branches):
        raise ReleaseError(f"HEAD {sha[:7]} is not on origin/main or an origin/release/* branch")
    runs = json.loads(gh("api", f"repos/{REPO}/commits/{sha}/check-runs?per_page=100")).get("check_runs", [])
    ok, problems = checks_green(runs)
    if not ok:
        raise ReleaseError(f"CI is not green on {sha[:7]}: {'; '.join(problems)}")
    if not args.apply:
        logger.info("Dry run: would tag {} at {} and push it. Add --apply to do it.", v, sha[:7])
        return 0
    git("tag", "-a", str(v), "-m", f"Release {v}", sha)
    git("push", "origin", str(v))
    logger.success("Tagged {} at {} and pushed it", v, sha[:7])
    return 0


def cmd_patch(args: argparse.Namespace) -> int:
    v = Version.parse(args.tag)
    if v.is_rc or v.patch == 0:
        raise ReleaseError("a patch is vMAJOR.MINOR.PATCH with PATCH above 0")
    branch = v.release_branch
    head = f"chore/{args.issue}-release-v{v.major}-{v.minor}-{v.patch}"
    git("fetch", "-q", "origin", "--tags")
    has_branch = bool(git("ls-remote", "--heads", "origin", branch))
    base = None if has_branch else latest_patch_tag(tags(), v.major, v.minor)
    if not has_branch and not base:
        raise ReleaseError(f"no {branch} and no v{v.major}.{v.minor}.x tag to cut it from")
    shas = []
    for pr in args.pr:
        info = json.loads(gh("pr", "view", str(pr), "--repo", REPO, "--json", "state,baseRefName,mergeCommit"))
        if info.get("state") != "MERGED" or info.get("baseRefName") != "main" or not info.get("mergeCommit"):
            raise ReleaseError(f"PR #{pr} is not merged into main; a patch fix lands on main first")
        shas.append(info["mergeCommit"]["oid"])
    shas.sort(key=lambda s: int(git("show", "-s", "--format=%ct", s)))  # the order they landed on main
    plan = f"{branch} ({'exists' if has_branch else f'cut from {base}'}), cherry-pick {', '.join(s[:7] for s in shas)}"
    if not args.apply:
        logger.info("Dry run: {}, PR {} -> {}. Add --apply to do it.", plan, head, branch)
        return 0
    if not has_branch:
        git("push", "origin", f"{base}^{{commit}}:refs/heads/{branch}")
        git("fetch", "-q", "origin", branch)
        logger.success("Cut {} from {}", branch, base)
    work = Path(tempfile.mkdtemp(prefix=f"release-{v}-"))
    git("worktree", "add", "-b", head, str(work), f"origin/{branch}")
    for sha in shas:
        try:
            git("cherry-pick", "-x", sha, cwd=work)
        except ReleaseError:
            raise ReleaseError(f"cherry-pick of {sha[:7]} conflicts; resolve it in {work}, then push {head}") from None
    git("push", "-u", "origin", head, cwd=work)
    body = (
        f"Refs #{args.issue}\n\nPatch {v}: cherry-picks onto `{branch}` (`git cherry-pick -x`) of "
        + ", ".join(f"#{p}" for p in args.pr)
        + ".\n\nRebase-merge once CI passes, so each fix keeps its own commit "
        "(web_docs/docs/development/release-process.md)."
    )
    url = gh("pr", "create", "--repo", REPO, "--base", branch, "--head", head, "--title", f"chore(release): {v}", "--body", body)
    git("worktree", "remove", str(work))
    logger.success("Opened {}", url)
    return 0


def cmd_publish(args: argparse.Namespace) -> int:
    v = Version.parse(args.tag)
    if not git("ls-remote", "--tags", "origin", f"refs/tags/{v}"):
        raise ReleaseError(f"{v} is not pushed; tag it first")
    git("fetch", "-q", "origin", "--tags")  # the notes read the tag locally, so a tag pushed from elsewhere is here too
    notes = notes_for(str(v), args.since, str(v), args.highlights, args.api_url)
    if not args.apply:
        print(notes)
        logger.info("Dry run: would create the GitHub Release {}{}. Add --apply to do it.", v, " (pre-release)" if v.is_rc else "")
        return 0
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
        fh.write(notes)
    argv = ["release", "create", str(v), "--repo", REPO, "--verify-tag", "--title", str(v), "--notes-file", fh.name]
    if v.is_rc:
        argv.append("--prerelease")
    logger.success("Published {}", gh(*argv))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("status", help="last tag, commits since it by type, and the deployed version")
    s.add_argument("--api-url", default=PROD_URL)
    n = sub.add_parser("notes", help="print the release notes as markdown")
    n.add_argument("tag")
    n.add_argument("--since", help="the tag or commit to start from (default: the previous release)")
    n.add_argument("--to", help="the commit to end at (default: the tag if it exists, else HEAD)")
    n.add_argument("--highlights", help="a file with 3-5 plain-language highlight lines")
    n.add_argument("--api-url", help="read data_version from this site's /api/version when it runs this tag")
    t = sub.add_parser("tag", help="tag HEAD and push the tag (refuses a dirty tree, a commit off main/release, red CI)")
    t.add_argument("tag")
    t.add_argument("--apply", action="store_true", help="create and push the tag (default: dry run)")
    p = sub.add_parser("patch", help="cherry-pick merged fixes onto release/vX.Y and open the patch PR")
    p.add_argument("tag")
    p.add_argument("--pr", type=int, action="append", required=True, help="a merged PR into main; repeat for more")
    p.add_argument("--issue", type=int, required=True, help="the chore(release): vX.Y.Z tracking issue")
    p.add_argument("--apply", action="store_true", help="push the branch and open the PR (default: dry run)")
    u = sub.add_parser("publish", help="create the GitHub Release for a pushed tag")
    u.add_argument("tag")
    u.add_argument("--since")
    u.add_argument("--highlights")
    u.add_argument("--api-url", default=PROD_URL)
    u.add_argument("--apply", action="store_true", help="create the GitHub Release (default: print the notes)")
    args = ap.parse_args(argv)
    commands = {"status": cmd_status, "notes": cmd_notes, "tag": cmd_tag, "patch": cmd_patch, "publish": cmd_publish}
    try:
        return commands[args.command](args)
    except ReleaseError as e:
        logger.error("{}", e)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
