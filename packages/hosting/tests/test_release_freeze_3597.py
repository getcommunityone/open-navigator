"""hosting.release freeze, pre-launch rc patches and the final tag on the release branch (#3597).

Every test runs against a throwaway git repo in ``tmp_path`` whose ``origin`` is a local bare repo: no network, and
nothing is pushed anywhere else. ``gh`` is faked.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import pytest
from hosting import release
from hosting.release import ReleaseError, Version

GREEN = [{"name": n, "status": "completed", "conclusion": "success"} for n in release.REQUIRED_CHECKS]


def sh(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


class FakeGh:
    """Answers the gh calls release.py makes; records them."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []
        self.green = True
        self.prs: dict[str, str] = {}  # PR number -> merge commit sha on main
        self.notes_seen: list[tuple[str, bool, str]] = []

    def __call__(self, *args: str) -> str:
        self.calls.append(args)
        if args[0] == "api":
            return json.dumps({"check_runs": GREEN if self.green else []})
        if args[:2] == ("pr", "view"):
            return json.dumps({"state": "MERGED", "baseRefName": "main", "mergeCommit": {"oid": self.prs[args[2]]}})
        if args[:2] == ("pr", "create"):
            return "https://github.com/getcommunityone/open-navigator/pull/9999"
        if args[:2] == ("release", "create"):
            path = args[args.index("--notes-file") + 1]
            self.notes_seen.append((path, Path(path).exists(), Path(path).read_text()))
            return "https://github.com/getcommunityone/open-navigator/releases/tag/" + args[2]
        raise AssertionError(f"unexpected gh call {args}")


class Repo:
    def __init__(self, root: Path) -> None:
        self.origin = root / "origin.git"
        self.work = root / "work"
        sh("init", "-q", "--bare", "-b", "main", str(self.origin))
        sh("clone", "-q", str(self.origin), str(self.work))
        self.n = 0

    def commit(self, subject: str, *, push: str | None = "main") -> str:
        self.n += 1
        (self.work / f"f{self.n}.txt").write_text(f"{self.n}\n")
        sh("add", "-A", cwd=self.work)
        sh("commit", "-q", "-m", subject, cwd=self.work)
        if push:
            sh("push", "-q", "origin", f"HEAD:refs/heads/{push}", cwd=self.work)
        return sh("rev-parse", "HEAD", cwd=self.work)

    def remote_tag(self, tag: str) -> str | None:
        out = sh("ls-remote", "--tags", str(self.origin), f"refs/tags/{tag}^{{}}")
        return out.split()[0] if out else None

    def remote_branch(self, branch: str) -> str | None:
        out = sh("ls-remote", "--heads", str(self.origin), branch)
        return out.split()[0] if out else None


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    cfg = tmp_path / "gitconfig"
    cfg.write_text(
        "[user]\n\tname = Release Test\n\temail = release-test@example.invalid\n"
        "[commit]\n\tgpgsign = false\n[tag]\n\tgpgsign = false\n[init]\n\tdefaultBranch = main\n"
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(cfg))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    r = Repo(tmp_path)
    monkeypatch.chdir(r.work)
    r.commit("feat(api): first (#1)")
    return r


@pytest.fixture
def gh(monkeypatch: pytest.MonkeyPatch) -> FakeGh:
    fake = FakeGh()
    monkeypatch.setattr(release, "gh", fake)
    return fake


def ns(**kw) -> argparse.Namespace:
    return argparse.Namespace(**kw)


# --- the pure rules -------------------------------------------------------------------------------------------------


def test_check_new_tag() -> None:
    tags = ["v1.0.0-rc.1", "v1.0.0-rc.3"]
    release.check_new_tag(Version.parse("v1.0.0-rc.4"), tags)
    release.check_new_tag(Version.parse("v1.0.0"), tags)
    with pytest.raises(ReleaseError, match="already exists"):
        release.check_new_tag(Version.parse("v1.0.0-rc.3"), tags)
    with pytest.raises(ReleaseError, match="use rc.4"):
        release.check_new_tag(Version.parse("v1.0.0-rc.2"), tags)
    with pytest.raises(ReleaseError, match="too late"):
        release.check_new_tag(Version.parse("v1.0.0-rc.5"), [*tags, "v1.0.0"])


def test_tag_branch() -> None:
    assert release.tag_branch(Version.parse("v1.0.0-rc.1"), False) == "main"
    assert release.tag_branch(Version.parse("v1.1.0"), False) == "main"
    assert release.tag_branch(Version.parse("v1.0.0-rc.4"), True) == "release/v1.0"
    assert release.tag_branch(Version.parse("v1.0.0"), True) == "release/v1.0"
    assert release.tag_branch(Version.parse("v1.0.1"), False) == "release/v1.0"


def test_check_freeze() -> None:
    release.check_freeze(Version.parse("v1.0.0-rc.3"), ["v1.0.0-rc.2"], False)
    for bad in ("v1.0.0", "v1.0.1-rc.1"):
        with pytest.raises(ReleaseError, match="vX.Y.0-rc.N"):
            release.check_freeze(Version.parse(bad), [], False)
    with pytest.raises(ReleaseError, match="already exists; fixes after the freeze use patch"):
        release.check_freeze(Version.parse("v1.0.0-rc.4"), ["v1.0.0-rc.3"], True)


def test_validate_patch_target() -> None:
    rv = release.validate_patch_target
    assert rv(Version.parse("v1.0.0-rc.4"), ["v1.0.0-rc.3"], True) is None
    assert rv(Version.parse("v1.0.0"), ["v1.0.0-rc.3"], True) is None
    assert rv(Version.parse("v1.0.1"), ["v1.0.0"], False) == "v1.0.0"
    assert rv(Version.parse("v1.0.2"), ["v1.0.0", "v1.0.1"], True) is None
    with pytest.raises(ReleaseError, match="freeze v1.0.0-rc.N"):
        rv(Version.parse("v1.0.0-rc.4"), ["v1.0.0-rc.3"], False)
    with pytest.raises(ReleaseError, match="freeze"):
        rv(Version.parse("v1.1.0"), ["v1.0.0"], False)
    with pytest.raises(ReleaseError, match="no v1.0.x tag"):
        rv(Version.parse("v1.0.1"), [], False)
    with pytest.raises(ReleaseError, match="too late"):
        rv(Version.parse("v1.0.0-rc.5"), ["v1.0.0"], True)


# --- freeze ---------------------------------------------------------------------------------------------------------


def test_freeze_dry_run_writes_nothing(repo: Repo, gh: FakeGh) -> None:
    assert release.cmd_freeze(ns(tag="v1.0.0-rc.3", commit="origin/main", apply=False)) == 0
    assert repo.remote_tag("v1.0.0-rc.3") is None
    assert repo.remote_branch("release/v1.0") is None
    assert sh("tag", "--list") == ""


def test_freeze_tags_and_cuts_the_release_branch(repo: Repo, gh: FakeGh) -> None:
    frozen = repo.commit("feat(map): second (#2)")
    repo.commit("feat(map): after the freeze point (#3)")
    assert release.cmd_freeze(ns(tag="v1.0.0-rc.3", commit=frozen, apply=True)) == 0
    assert repo.remote_tag("v1.0.0-rc.3") == frozen
    assert repo.remote_branch("release/v1.0") == frozen
    with pytest.raises(ReleaseError, match="already exists; fixes after the freeze use patch"):
        release.cmd_freeze(ns(tag="v1.0.0-rc.4", commit="origin/main", apply=True))


def test_freeze_refuses_a_commit_off_main_and_red_ci(repo: Repo, gh: FakeGh) -> None:
    side = repo.commit("feat(x): unmerged work (#4)", push="feat/4-x")
    with pytest.raises(ReleaseError, match="not on origin/main"):
        release.cmd_freeze(ns(tag="v1.0.0-rc.3", commit=side, apply=True))
    gh.green = False
    with pytest.raises(ReleaseError, match="CI is not green"):
        release.cmd_freeze(ns(tag="v1.0.0-rc.3", commit="origin/main", apply=True))
    assert repo.remote_branch("release/v1.0") is None and repo.remote_tag("v1.0.0-rc.3") is None


# --- the launch path: freeze, rc fixes by patch, final tag on the release branch -------------------------------------


def _merge_patch_pr(repo: Repo, head: str, branch: str) -> None:
    """Stand-in for rebase-merging the patch PR on GitHub: fast-forward the release branch to the PR head."""
    sh("fetch", "-q", "origin")
    sh("push", "-q", "origin", f"refs/remotes/origin/{head}:refs/heads/{branch}")


def test_launch_path_end_to_end(repo: Repo, gh: FakeGh) -> None:
    frozen = sh("rev-parse", "HEAD")
    assert release.cmd_freeze(ns(tag="v1.0.0-rc.3", commit="origin/main", apply=True)) == 0

    # Main keeps moving; a launch blocker is fixed on main first.
    repo.commit("feat(topics): next sprint work (#10)")
    fix = repo.commit("fix(footer): launch blocker (#11)")
    gh.prs["11"] = fix

    # An rc tag on main is refused once the release branch exists.
    with pytest.raises(ReleaseError, match="not on origin/release/v1.0"):
        release.cmd_tag(ns(tag="v1.0.0-rc.4", ref="HEAD", apply=True))

    # Dry run pushes nothing.
    assert release.cmd_patch(ns(tag="v1.0.0-rc.4", pr=[11], issue=3620, apply=False)) == 0
    assert repo.remote_branch("chore/3620-release-v1-0-0-rc-4") is None

    assert release.cmd_patch(ns(tag="v1.0.0-rc.4", pr=[11], issue=3620, apply=True)) == 0
    head = "chore/3620-release-v1-0-0-rc-4"
    pr_head = repo.remote_branch(head)
    assert pr_head is not None
    sh("fetch", "-q", "origin")
    log = sh("log", "--format=%s%n%b", f"{frozen}..origin/{head}")
    assert "fix(footer): launch blocker (#11)" in log and f"cherry picked from commit {fix}" in log
    assert "next sprint work" not in log  # only the picked fix rides along
    create = next(c for c in gh.calls if c[:2] == ("pr", "create"))
    assert create[create.index("--base") + 1] == "release/v1.0"
    body = create[create.index("--body") + 1]
    assert "Refs #3620" in body and "tag v1.0.0-rc.4 --ref origin/release/v1.0 --apply" in body
    assert repo.remote_branch("release/v1.0") == frozen  # nothing lands until the PR merges

    _merge_patch_pr(repo, head, "release/v1.0")
    assert release.cmd_tag(ns(tag="v1.0.0-rc.4", ref="origin/release/v1.0", apply=True)) == 0
    assert repo.remote_tag("v1.0.0-rc.4") == pr_head

    # The real deploy: the final tag on the release branch.
    assert release.cmd_tag(ns(tag="v1.0.0", ref="origin/release/v1.0", apply=False)) == 0
    assert repo.remote_tag("v1.0.0") is None
    assert release.cmd_tag(ns(tag="v1.0.0", ref="origin/release/v1.0", apply=True)) == 0
    assert repo.remote_tag("v1.0.0") == pr_head
    with pytest.raises(ReleaseError, match="too late"):
        release.cmd_tag(ns(tag="v1.0.0-rc.5", ref="origin/release/v1.0", apply=True))

    # After launch, a patch release uses the same branch.
    fix2 = repo.commit("fix(api): after launch (#12)")
    gh.prs["12"] = fix2
    assert release.cmd_patch(ns(tag="v1.0.1", pr=[12], issue=3630, apply=True)) == 0
    assert repo.remote_branch("chore/3630-release-v1-0-1") is not None


def test_patch_rc_needs_a_freeze_first(repo: Repo, gh: FakeGh) -> None:
    gh.prs["5"] = repo.commit("fix(x): a fix (#5)")
    with pytest.raises(ReleaseError, match="freeze v1.0.0-rc.N"):
        release.cmd_patch(ns(tag="v1.0.0-rc.4", pr=[5], issue=1, apply=True))
    assert repo.remote_branch("release/v1.0") is None


def test_patch_refuses_a_pr_already_on_the_release_branch(repo: Repo, gh: FakeGh) -> None:
    gh.prs["6"] = repo.commit("fix(x): merged before the freeze (#6)")
    assert release.cmd_freeze(ns(tag="v1.0.0-rc.3", commit="origin/main", apply=True)) == 0
    with pytest.raises(ReleaseError, match="already on release/v1.0"):
        release.cmd_patch(ns(tag="v1.0.0-rc.4", pr=[6], issue=1, apply=True))


def test_tag_refuses_dirty_tree_only_for_head(repo: Repo, gh: FakeGh) -> None:
    (repo.work / "dirty.txt").write_text("x")
    with pytest.raises(ReleaseError, match="uncommitted"):
        release.cmd_tag(ns(tag="v1.0.0-rc.1", ref="HEAD", apply=True))
    assert release.cmd_tag(ns(tag="v1.0.0-rc.1", ref="origin/main", apply=True)) == 0
    assert repo.remote_tag("v1.0.0-rc.1") == sh("rev-parse", "origin/main")


def test_tag_refuses_red_ci_and_commit_off_main(repo: Repo, gh: FakeGh) -> None:
    side = repo.commit("feat(x): unmerged (#7)", push="feat/7-x")
    with pytest.raises(ReleaseError, match="not on origin/main"):
        release.cmd_tag(ns(tag="v1.0.0-rc.1", ref=side, apply=True))
    gh.green = False
    with pytest.raises(ReleaseError, match="CI is not green"):
        release.cmd_tag(ns(tag="v1.0.0-rc.1", ref="origin/main", apply=True))
    assert repo.remote_tag("v1.0.0-rc.1") is None


# --- publish --------------------------------------------------------------------------------------------------------


def test_publish_deletes_its_notes_file(repo: Repo, gh: FakeGh) -> None:
    first = sh("rev-list", "--max-parents=0", "HEAD")
    repo.commit("fix(api): something (#8)")
    assert release.cmd_tag(ns(tag="v1.0.0-rc.1", ref="origin/main", apply=True)) == 0
    args = ns(tag="v1.0.0-rc.1", since=first, highlights=None, api_url=None, apply=True)
    assert release.cmd_publish(args) == 0
    path, existed, text = gh.notes_seen[0]
    assert existed and "## Fixes" in text
    assert not Path(path).exists()
    create = next(c for c in gh.calls if c[:2] == ("release", "create"))
    assert "--prerelease" in create


# --- cherry-picks are seen as already shipped (#3600) ----------------------------------------------------------------


def _ship_v1_0_1(repo: Repo, gh: FakeGh) -> dict[str, str]:
    """Freeze rc.3, carry a blocker as rc.4, tag v1.0.0, then ship a patch v1.0.1; main moves on throughout."""
    assert release.cmd_freeze(ns(tag="v1.0.0-rc.3", commit="origin/main", apply=True)) == 0
    shas = {"next": repo.commit("feat(topics): next sprint work (#10)")}
    shas["blocker"] = gh.prs["11"] = repo.commit("fix(footer): launch blocker (#11)")
    assert release.cmd_patch(ns(tag="v1.0.0-rc.4", pr=[11], issue=3620, apply=True)) == 0
    _merge_patch_pr(repo, "chore/3620-release-v1-0-0-rc-4", "release/v1.0")
    assert release.cmd_tag(ns(tag="v1.0.0-rc.4", ref="origin/release/v1.0", apply=True)) == 0
    assert release.cmd_tag(ns(tag="v1.0.0", ref="origin/release/v1.0", apply=True)) == 0
    shas["patch"] = gh.prs["12"] = repo.commit("fix(api): after launch (#12)")
    assert release.cmd_patch(ns(tag="v1.0.1", pr=[12], issue=3630, apply=True)) == 0
    _merge_patch_pr(repo, "chore/3630-release-v1-0-1", "release/v1.0")
    assert release.cmd_tag(ns(tag="v1.0.1", ref="origin/release/v1.0", apply=True)) == 0
    shas["new"] = repo.commit("fix(map): new in v1.1.0 (#13)")
    return shas


def _leftovers(repo: Repo) -> tuple[list[str], list[str]]:
    worktrees = [ln for ln in sh("worktree", "list", "--porcelain").splitlines() if ln.startswith("worktree ")]
    branches = sh("branch", "--list", "chore/*", "--format=%(refname:short)").splitlines()
    return worktrees, branches


def test_notes_for_next_minor_leave_out_fixes_shipped_in_patches(repo: Repo, gh: FakeGh) -> None:
    _ship_v1_0_1(repo, gh)
    sh("fetch", "-q", "origin", "--tags")
    notes = release.notes_for("v1.1.0", None, "origin/main", None, None)
    assert "Changes since v1.0.1." in notes
    assert "new in v1.1.0" in notes and "next sprint work" in notes
    assert "launch blocker" not in notes  # shipped in v1.0.0-rc.4 / v1.0.0
    assert "after launch" not in notes  # shipped in v1.0.1


def test_notes_match_a_pick_by_its_trailer_when_the_patch_changed(repo: Repo, gh: FakeGh) -> None:
    """A pick whose conflict resolution changed the patch still counts, by its -x trailer."""
    (repo.work / "shared.txt").write_text("a\n")
    sh("add", "-A", cwd=repo.work)
    sh("commit", "-q", "-m", "feat(x): shared file (#21)", cwd=repo.work)
    sh("push", "-q", "origin", "HEAD:refs/heads/main", cwd=repo.work)
    sh("tag", "-a", "v1.0.0", "-m", "Release v1.0.0", "HEAD", cwd=repo.work)
    fix = repo.commit("fix(y): the fix (#22)")
    # The release branch gets the fix with a different patch, as a hand-resolved pick would.
    sh("checkout", "-q", "-b", "rel", "v1.0.0", cwd=repo.work)
    (repo.work / "shared.txt").write_text("a\nresolved\n")
    sh("add", "-A", cwd=repo.work)
    sh("commit", "-q", "-m", f"fix(y): the fix (#22)\n\n(cherry picked from commit {fix})", cwd=repo.work)
    sh("tag", "-a", "v1.0.1", "-m", "Release v1.0.1", "HEAD", cwd=repo.work)
    sh("checkout", "-q", "main", cwd=repo.work)
    subjects = release.subjects_between("v1.0.1", "main")
    assert "fix(y): the fix (#22)" not in subjects


def test_patch_skips_a_pr_already_cherry_picked_and_picks_the_rest(repo: Repo, gh: FakeGh) -> None:
    shas = _ship_v1_0_1(repo, gh)
    gh.prs["14"] = repo.commit("fix(api): second patch (#14)")
    # #11 shipped in rc.4 and #12 in v1.0.1, both as cherry-picks with new shas.
    assert release.cmd_patch(ns(tag="v1.0.2", pr=[11, 12, 14], issue=3640, apply=True)) == 0
    sh("fetch", "-q", "origin")
    log = sh("log", "--format=%s%n%b", "origin/release/v1.0..origin/chore/3640-release-v1-0-2")
    assert "second patch (#14)" in log
    assert shas["blocker"] not in log and shas["patch"] not in log
    assert _leftovers(repo) == ([f"worktree {repo.work}"], [])


def test_patch_refuses_when_every_pr_is_already_picked(repo: Repo, gh: FakeGh) -> None:
    _ship_v1_0_1(repo, gh)
    with pytest.raises(ReleaseError, match="every PR is already on release/v1.0"):
        release.cmd_patch(ns(tag="v1.0.2", pr=[11, 12], issue=3640, apply=True))
    assert repo.remote_branch("chore/3640-release-v1-0-2") is None
    assert _leftovers(repo) == ([f"worktree {repo.work}"], [])


def test_patch_cleans_up_after_a_conflict(repo: Repo, gh: FakeGh) -> None:
    (repo.work / "shared.txt").write_text("one\n")
    sh("add", "-A", cwd=repo.work)
    sh("commit", "-q", "-m", "feat(x): shared (#30)", cwd=repo.work)
    sh("push", "-q", "origin", "HEAD:refs/heads/main", cwd=repo.work)
    assert release.cmd_freeze(ns(tag="v1.0.0-rc.3", commit="origin/main", apply=True)) == 0
    (repo.work / "shared.txt").write_text("two\n")
    sh("commit", "-q", "-am", "feat(x): main changes it (#31)", cwd=repo.work)
    (repo.work / "shared.txt").write_text("three\n")
    sh("commit", "-q", "-am", "fix(x): needs #31 (#32)", cwd=repo.work)
    sh("push", "-q", "origin", "HEAD:refs/heads/main", cwd=repo.work)
    gh.prs["32"] = sh("rev-parse", "HEAD")
    with pytest.raises(ReleaseError, match="conflicts"):
        release.cmd_patch(ns(tag="v1.0.0-rc.4", pr=[32], issue=3650, apply=True))
    assert repo.remote_branch("chore/3650-release-v1-0-0-rc-4") is None
    assert _leftovers(repo) == ([f"worktree {repo.work}"], [])
