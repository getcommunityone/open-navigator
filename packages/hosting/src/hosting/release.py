"""Tag, freeze, note, patch and publish a product release (#3594, #3597, web_docs/docs/development/release-process.md).

One product version covers what runs at communityone.com, and the git tag (``vMAJOR.MINOR.PATCH[-rc.N]``) is its single
source of truth. Squash merges leave one Conventional Commit per PR on main, so the release notes are a grouped
``git log`` between two tags.

Every command that changes something is a dry run unless ``--apply`` is given, and the release checklist says which
steps wait for the owner's yes (the v1.0.0 tag and its GitHub Release among them).

  python -m hosting.release status
  python -m hosting.release notes v1.1.0 [--since v1.0.0] [--highlights FILE]
  python -m hosting.release tag v1.0.0-rc.1 [--ref REF] [--apply]
  python -m hosting.release freeze v1.0.0-rc.3 [--commit REF] [--apply]
  python -m hosting.release patch v1.0.0-rc.4 --pr 3601 [--pr 3610] --issue 3620 [--apply]
  python -m hosting.release tag v1.0.0 --ref origin/release/v1.0 [--apply]
  python -m hosting.release publish v1.0.0 [--highlights FILE] [--apply]

Where a tag goes: ``vX.Y.0`` and its release candidates sit on main until ``freeze`` cuts ``release/vX.Y``; from then
on, and for every ``vX.Y.Z`` with Z above 0, they sit on ``release/vX.Y``. Fixes reach the release branch only by
``patch`` (cherry-picks of PRs already merged to main).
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


def _versions(tags: list[str]) -> list[Version]:
    out = []
    for tag in tags:
        try:
            out.append(Version.parse(tag))
        except ReleaseError:
            continue
    return out


def check_new_tag(target: Version, tags: list[str]) -> None:
    """Refuse a tag that exists, an rc of a release already tagged, or an rc number not above the last one."""
    if str(target) in tags:
        raise ReleaseError(f"{target} already exists")
    base = (target.major, target.minor, target.patch)
    same = [v for v in _versions(tags) if (v.major, v.minor, v.patch) == base]
    if target.is_rc:
        if any(not v.is_rc for v in same):
            raise ReleaseError(f"v{'.'.join(map(str, base))} is already tagged; a release candidate of it comes too late")
        rcs = [v.rc for v in same if v.rc is not None]
        if rcs and target.rc is not None and target.rc <= max(rcs):
            raise ReleaseError(f"{target} must come after rc.{max(rcs)}; use rc.{max(rcs) + 1}")


def tag_branch(target: Version, has_release_branch: bool) -> str:
    """The branch a new tag must sit on: ``release/vX.Y`` once it exists (and always for a patch), else ``main``."""
    if target.patch > 0 or has_release_branch:
        return target.release_branch
    return "main"


def check_freeze(target: Version, tags: list[str], has_release_branch: bool) -> None:
    """A freeze tags ``vX.Y.0-rc.N`` on main and cuts ``release/vX.Y`` from it, once per minor or major release."""
    if not target.is_rc or target.patch != 0:
        raise ReleaseError("a freeze tags a release candidate of a minor or major release: vX.Y.0-rc.N")
    if has_release_branch:
        raise ReleaseError(f"{target.release_branch} already exists; fixes after the freeze use patch")
    check_new_tag(target, tags)


def validate_patch_target(target: Version, tags: list[str], has_release_branch: bool) -> str | None:
    """Check a patch target; return the final tag to cut ``release/vX.Y`` from, or None when the branch exists.

    - ``vX.Y.Z-rc.N`` or ``vX.Y.0``: fixes after the freeze, before that release is tagged. The release branch must
      exist (``freeze`` cuts it); a branch is never cut from a release candidate.
    - ``vX.Y.Z`` with Z above 0: a patch to a shipped release. Cuts ``release/vX.Y`` from the latest ``vX.Y.x`` tag
      when the branch doesn't exist yet.
    """
    check_new_tag(target, tags)
    if target.is_rc or target.patch == 0:
        if not has_release_branch:
            raise ReleaseError(
                f"no {target.release_branch}: cut it first with "
                f"`python -m hosting.release freeze v{target.major}.{target.minor}.0-rc.N --apply`"
            )
        return None
    if has_release_branch:
        return None
    base = latest_patch_tag(tags, target.major, target.minor)
    if not base:
        raise ReleaseError(f"no {target.release_branch} and no v{target.major}.{target.minor}.x tag to cut it from")
    return base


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


def is_ancestor(sha: str, ref: str) -> bool:
    """Whether ``sha`` is on ``ref`` (git merge-base --is-ancestor)."""
    return subprocess.run(["git", "merge-base", "--is-ancestor", sha, ref], capture_output=True, check=False).returncode == 0


def remote_branch_exists(branch: str) -> bool:
    return bool(git("ls-remote", "--heads", "origin", branch))


def resolve(ref: str) -> str:
    """The full sha of a commit-ish (a branch, tag or sha)."""
    return git("rev-parse", "--verify", f"{ref}^{{commit}}")


def require_green(sha: str) -> None:
    runs = json.loads(gh("api", f"repos/{REPO}/commits/{sha}/check-runs?per_page=100")).get("check_runs", [])
    ok, problems = checks_green(runs)
    if not ok:
        raise ReleaseError(f"CI is not green on {sha[:7]}: {'; '.join(problems)}")


def push_new_tag(v: Version, sha: str, *extra_refspecs: str) -> None:
    """Create the annotated tag and push it (with any extra refspecs) in one atomic push; undo the local tag on failure."""
    git("tag", "-a", str(v), "-m", f"Release {v}", sha)
    try:
        git("push", "--atomic", "origin", f"refs/tags/{v}", *extra_refspecs)
    except ReleaseError:
        git("tag", "-d", str(v))
        raise


PICKED_RE = re.compile(r"\(cherry picked from commit ([0-9a-f]{7,40})\)")


def picked_from(since: str, to: str) -> set[str]:
    """The commits that ``since`` carries as ``git cherry-pick -x`` picks: shas named by a trailer on ``to..since``."""
    return set(PICKED_RE.findall(git("log", "--format=%B", f"{to}..{since}")))


def subjects_between(since: str, to: str) -> list[str]:
    """Subjects of the commits on ``to`` that ``since`` doesn't already have, oldest first.

    A fix shipped in a patch or a post-freeze rc reached ``since`` as a cherry-pick with a new sha, so ``since..to``
    would list it again. It is left out when its patch matches a commit on ``since`` (``--cherry-pick``) or when a
    pick on ``since`` names it in its ``(cherry picked from commit <sha>)`` trailer (a pick whose patch changed).
    """
    out = git("log", "--reverse", "--no-merges", "--cherry-pick", "--right-only", "--format=%H %s", f"{since}...{to}")
    picked = picked_from(since, to)
    subjects = []
    for line in out.splitlines():
        sha, _, subject = line.partition(" ")
        if subject.strip() and not any(sha.startswith(p) for p in picked):
            subjects.append(subject)
    return subjects


def already_picked(sha: str, ref: str) -> bool:
    """Whether ``sha``'s change is on ``ref``: the commit itself, a ``-x`` pick naming it, or a pick with its patch-id."""
    if is_ancestor(sha, ref):
        return True
    if git("log", "-1", "--format=%H", "-F", f"--grep=(cherry picked from commit {sha})", ref):
        return True
    return git("cherry", ref, sha, f"{sha}^").startswith("-")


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
    ref = getattr(args, "ref", None) or "HEAD"
    if ref == "HEAD" and git("status", "--porcelain"):
        raise ReleaseError("the work tree has uncommitted changes")
    git("fetch", "-q", "origin", "--tags")
    check_new_tag(v, tags())
    sha = resolve(ref)
    branch = tag_branch(v, remote_branch_exists(v.release_branch))
    if not is_ancestor(sha, f"origin/{branch}"):
        raise ReleaseError(f"{ref} ({sha[:7]}) is not on origin/{branch}, where {v} belongs")
    require_green(sha)
    if not args.apply:
        logger.info("Dry run: would tag {} at {} on {} and push it. Add --apply to do it.", v, sha[:7], branch)
        return 0
    push_new_tag(v, sha)
    logger.success("Tagged {} at {} on {} and pushed it", v, sha[:7], branch)
    return 0


def cmd_freeze(args: argparse.Namespace) -> int:
    v = Version.parse(args.tag)
    git("fetch", "-q", "origin", "--tags")
    branch = v.release_branch
    check_freeze(v, tags(), remote_branch_exists(branch))
    sha = resolve(args.commit)
    if not is_ancestor(sha, "origin/main"):
        raise ReleaseError(f"{args.commit} ({sha[:7]}) is not on origin/main; a freeze starts from main")
    require_green(sha)
    if not args.apply:
        logger.info("Dry run: would tag {} at {} and cut {} from it. Add --apply to do it.", v, sha[:7], branch)
        return 0
    push_new_tag(v, sha, f"{sha}:refs/heads/{branch}")
    logger.success("Froze {}: tagged {} at {} and cut {} from it", branch, v, sha[:7], branch)
    return 0


def cmd_patch(args: argparse.Namespace) -> int:
    v = Version.parse(args.tag)
    branch = v.release_branch
    head = f"chore/{args.issue}-release-{str(v).replace('.', '-')}"
    git("fetch", "-q", "origin", "--tags")
    has_branch = remote_branch_exists(branch)
    base = validate_patch_target(v, tags(), has_branch)
    shas: list[str] = []
    prs: list[int] = []
    for pr in args.pr:
        info = json.loads(gh("pr", "view", str(pr), "--repo", REPO, "--json", "state,baseRefName,mergeCommit"))
        if info.get("state") != "MERGED" or info.get("baseRefName") != "main" or not info.get("mergeCommit"):
            raise ReleaseError(f"PR #{pr} is not merged into main; a fix lands on main first")
        sha = info["mergeCommit"]["oid"]
        if already_picked(sha, f"origin/{branch}" if has_branch else str(base)):
            logger.warning("PR #{} ({}) is already on {}; skipping it", pr, sha[:7], branch)
            continue
        shas.append(sha)
        prs.append(pr)
    if not shas:
        raise ReleaseError(f"every PR is already on {branch}; nothing to patch")
    shas.sort(key=lambda s: int(git("show", "-s", "--format=%ct", s)))  # the order they landed on main
    plan = f"{branch} ({'exists' if has_branch else f'cut from {base}'}), cherry-pick {', '.join(s[:7] for s in shas)}"
    then = f"python -m hosting.release tag {v} --ref origin/{branch} --apply"
    if not args.apply:
        logger.info("Dry run: {}, PR {} -> {}. After it merges: {}. Add --apply to do it.", plan, head, branch, then)
        return 0
    if not has_branch:
        git("push", "origin", f"{base}^{{commit}}:refs/heads/{branch}")
        logger.success("Cut {} from {}", branch, base)
    git("fetch", "-q", "origin", branch)
    work = Path(tempfile.mkdtemp(prefix=f"release-{v}-"))
    git("worktree", "add", "-b", head, str(work), f"origin/{branch}")
    try:
        for sha in shas:
            try:
                git("cherry-pick", "-x", sha, cwd=work)
            except ReleaseError:
                raise ReleaseError(
                    f"cherry-pick of {sha[:7]} onto {branch} conflicts; nothing was pushed. It needs an earlier fix "
                    f"from main: add that PR with --pr, or pick it by hand onto a branch off origin/{branch}"
                ) from None
        git("push", "-u", "origin", head, cwd=work)
        body = (
            f"Refs #{args.issue}\n\n{v}: cherry-picks onto `{branch}` (`git cherry-pick -x`) of "
            + ", ".join(f"#{p}" for p in prs)
            + ".\n\nRebase-merge once CI passes, so each fix keeps its own commit, then tag it:\n\n"
            f"```\n{then}\n```\n\n(web_docs/docs/development/release-process.md)"
        )
        url = gh(
            "pr", "create", "--repo", REPO, "--base", branch, "--head", head, "--title", f"chore(release): {v}", "--body", body
        )
    finally:
        # The temp worktree and the local branch go either way: on success the branch lives on origin.
        subprocess.run(["git", "worktree", "remove", "--force", str(work)], capture_output=True, check=False)
        subprocess.run(["git", "branch", "-D", head], capture_output=True, check=False)
    logger.success("Opened {}. After it merges: {}", url, then)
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
    notes_file = Path(fh.name)
    try:
        argv = ["release", "create", str(v), "--repo", REPO, "--verify-tag", "--title", str(v), "--notes-file", str(notes_file)]
        if v.is_rc:
            argv.append("--prerelease")
        logger.success("Published {}", gh(*argv))
    finally:
        notes_file.unlink(missing_ok=True)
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
    t = sub.add_parser(
        "tag", help="tag a commit and push the tag (refuses a dirty tree, a commit off its branch, red CI)"
    )
    t.add_argument("tag")
    t.add_argument(
        "--ref",
        default="HEAD",
        help="the commit to tag (default: HEAD); for example origin/release/v1.0 after a patch PR merges",
    )
    t.add_argument("--apply", action="store_true", help="create and push the tag (default: dry run)")
    f = sub.add_parser("freeze", help="tag vX.Y.0-rc.N on a green main commit and cut release/vX.Y from it")
    f.add_argument("tag", help="the release candidate, vX.Y.0-rc.N")
    f.add_argument("--commit", default="origin/main", help="the main commit to freeze (default: origin/main)")
    f.add_argument("--apply", action="store_true", help="push the tag and the release branch (default: dry run)")
    p = sub.add_parser(
        "patch", help="cherry-pick merged fixes onto release/vX.Y and open the PR (a patch, or the next rc before launch)"
    )
    p.add_argument("tag", help="vX.Y.Z (Z above 0), or vX.Y.Z-rc.N / vX.Y.0 after a freeze")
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
    commands = {
        "status": cmd_status,
        "notes": cmd_notes,
        "tag": cmd_tag,
        "freeze": cmd_freeze,
        "patch": cmd_patch,
        "publish": cmd_publish,
    }
    try:
        return commands[args.command](args)
    except ReleaseError as e:
        logger.error("{}", e)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
