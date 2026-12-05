"""Automated writer for pull_requests/pr-<n>-review.md (#648)."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "scripts" / "auto_pr_review.py"


@pytest.fixture(scope="module")
def apr():
    spec = importlib.util.spec_from_file_location("auto_pr_review", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_build_review_approve_when_clean(apr):
    body = apr.build_review(
        pr_number=1,
        title="ci(test): example",
        branch="ci/648-pr-review-auto",
        author="bot",
        files=[".github/scripts/auto_pr_review.py"],
        blocking=[],
        head_sha="abc123" * 6 + "abcd",
    )
    assert "verdict: approve" in body
    assert apr.has_valid_verdict(body)
    assert apr.parse_verdict(body) == "approve"


def test_build_review_request_changes_on_blocking(apr):
    body = apr.build_review(
        pr_number=2,
        title="bad",
        branch="feat/1-x",
        author="x",
        files=["api/main.py"],
        blocking=["Possible secret or credential pattern matched: `x`"],
        head_sha="deadbeef" * 5,
    )
    assert apr.parse_verdict(body) == "request-changes"


def test_scan_diff_finds_credential_shaped_token(apr):
    # Shape matches auto_pr_review._SECRET_PATTERNS without a PEM block (pre-commit).
    fake = "api_key=" + ("x" * 24)
    diff = (
        "diff --git a/x.py b/x.py\n"
        "--- a/x.py\n+++ b/x.py\n"
        "@@ -0,0 +1 @@\n"
        f"+{fake}\n"
    )
    assert apr.scan_diff(diff)


def test_only_review_files_loop_guard(apr):
    assert apr.only_review_files(["pull_requests/pr-9-review.md"]) is True
    assert apr.only_review_files(["pull_requests/pr-9-review.md", "api/main.py"]) is False
    assert apr.only_review_files([]) is False


def test_main_leaves_non_bot_review_alone(apr, tmp_path, monkeypatch):
    (tmp_path / "pull_requests").mkdir()
    path = tmp_path / "pull_requests" / "pr-7-review.md"
    original = "---\nverdict: approve\nreviewer: human\n---\n# ok\n"
    path.write_text(original, encoding="utf-8")
    monkeypatch.setattr(apr, "git_changed_files", lambda *a, **k: ["api/x.py"])
    monkeypatch.setattr(
        "sys.argv",
        ["auto_pr_review.py", "--pr", "7", "--repo-root", str(tmp_path), "--title", "t"],
    )
    assert apr.main() == 0
    assert path.read_text(encoding="utf-8") == original


# A title that broke the job on #893 and one that tries to run commands (#895).
HOSTILE_TITLES = [
    'fix(web_app): turn it into "Explore [measure] in [place]" that fits one screen',
    "it's `touch {marker}` and $(touch {marker}) and ${{HOME}} and \"; touch {marker}; echo \"",
    "--force",
]


@pytest.mark.parametrize("raw", HOSTILE_TITLES)
def test_main_writes_the_title_as_given(apr, tmp_path, monkeypatch, raw):
    import json

    title = raw.format(marker=tmp_path / "pwned")
    monkeypatch.setattr(apr, "git_changed_files", lambda *a, **k: ["api/x.py"])
    monkeypatch.setattr(apr, "git_diff", lambda *a, **k: "")
    monkeypatch.setattr(apr.subprocess, "check_output", lambda *a, **k: "abc123\n")
    # The workflow passes --title=VALUE so a title that starts with "-" stays a value.
    monkeypatch.setattr(
        "sys.argv",
        ["auto_pr_review.py", "--pr", "7", "--repo-root", str(tmp_path),
         f"--title={title}", "--branch=fix/895-x", "--author=someone"],
    )
    assert apr.main() == 0
    text = (tmp_path / "pull_requests" / "pr-7-review.md").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("title: "))
    assert json.loads(line[len("title: "):]) == title
    assert f"# PR Review: {title}\n" in text
    assert not (tmp_path / "pwned").exists()


UNTRUSTED = ("github.event.pull_request.title", "github.event.pull_request.body", "github.head_ref",
             "github.base_ref", "github.event.pull_request.user.login", "github.event.pull_request.head.ref")


def _auto_review_steps():
    import yaml

    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "pr-conventions.yml").read_text(encoding="utf-8"))
    return wf["jobs"]["auto-review"]["steps"]


def test_no_run_block_expands_pr_fields_into_the_shell():
    # ${{ }} is pasted into the script before bash reads it, so a quote in a title ends the argument (#895).
    for step in _auto_review_steps():
        for field in UNTRUSTED:
            assert field not in step.get("run", ""), f"{step.get('name')}: {field} inside run:"


@pytest.mark.parametrize("raw", HOSTILE_TITLES)
def test_review_step_runs_with_a_hostile_title_and_executes_none_of_it(tmp_path, raw):
    import os
    import re
    import shutil
    import subprocess
    import sys

    step = next(s for s in _auto_review_steps() if s.get("name") == "Write review if missing or stale")
    marker = tmp_path / "pwned"
    title = raw.format(marker=marker)
    repo = tmp_path / "repo"
    (repo / ".github" / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, repo / ".github" / "scripts" / "auto_pr_review.py")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(repo)]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "base"], check=True)
    subprocess.run([*git, "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)
    (repo / "x.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "change"], check=True)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "python").symlink_to(sys.executable)
    # The values GitHub would put in the step's env: block for this pull request.
    fake = {
        "github.event.pull_request.number": "7",
        "github.base_ref": "main",
        "github.event.pull_request.title": title,
        "github.head_ref": "fix/895-pr-title-env",
        "github.event.pull_request.user.login": "someone",
    }
    env = {**os.environ, "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}
    env.pop("GEMINI_API_KEY", None)
    env.pop("GOOGLE_API_KEY", None)
    expand = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")
    for name, value in (step.get("env") or {}).items():
        expr = expand.fullmatch(str(value))
        if expr and expr.group(1) in fake:
            env[name] = fake[expr.group(1)]
    # Expand ${{ }} in run: the way Actions does, by pasting the text in before bash parses it.
    script = expand.sub(lambda m: fake[m.group(1)], step["run"])
    proc = subprocess.run(["bash", "-e", "-c", script], cwd=repo, env=env, capture_output=True, text=True, check=False)
    assert not marker.exists(), "part of the title ran as a command"
    assert proc.returncode == 0, proc.stderr
    text = (repo / "pull_requests" / "pr-7-review.md").read_text(encoding="utf-8")
    assert f"# PR Review: {title}\n" in text
    assert "branch: fix/895-pr-title-env" in text and "author: someone" in text


def _init_race_repos(tmp_path, branch="fix/833-race"):
    """Create a bare origin plus two clones (bot checkout and concurrent author checkout)."""
    import subprocess

    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", str(origin)], check=True)

    author = tmp_path / "author"
    subprocess.run(["git", "clone", "-q", str(origin), str(author)], check=True)
    git_a = ["git", "-c", "user.name=author", "-c", "user.email=a@t", "-C", str(author)]
    subprocess.run([*git_a, "checkout", "-qb", branch], check=True)
    (author / "app.py").write_text("v = 1\n", encoding="utf-8")
    subprocess.run([*git_a, "add", "app.py"], check=True)
    subprocess.run([*git_a, "commit", "-qm", "feat: initial"], check=True)
    subprocess.run([*git_a, "push", "-qu", "origin", branch], check=True)

    bot = tmp_path / "bot"
    subprocess.run(["git", "clone", "-q", "-b", branch, str(origin), str(bot)], check=True)
    # Actions checks out the commit detached, just like actions/checkout@v4 with ref: head.sha.
    sha = subprocess.check_output(["git", "-C", str(bot), "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["git", "-C", str(bot), "checkout", "-q", sha], check=True)
    return origin, author, bot, branch


def test_push_step_exits_zero_when_author_already_pushed_review(tmp_path):
    """#833: if the author pushes pull_requests/pr-N-review.md while auto-review runs, the job
    skips its push, exits 0, and keeps the author's review untouched."""
    import os
    import subprocess

    origin, author, bot, branch = _init_race_repos(tmp_path)
    # Author pushes their own written review while the bot job is running.
    git_a = ["git", "-c", "user.name=author", "-c", "user.email=a@t", "-C", str(author)]
    (author / "pull_requests").mkdir()
    author_review = "---\nverdict: approve\nreviewer: subagent and coordinator\n---\n# Author review\n"
    (author / "pull_requests" / "pr-7-review.md").write_text(author_review, encoding="utf-8")
    subprocess.run([*git_a, "add", "pull_requests/pr-7-review.md"], check=True)
    subprocess.run([*git_a, "commit", "-qm", "docs(pr-7): written review"], check=True)
    subprocess.run([*git_a, "push", "-q", "origin", branch], check=True)

    # Bot wrote its own automated review on the stale SHA.
    (bot / "pull_requests").mkdir()
    (bot / "pull_requests" / "pr-7-review.md").write_text(
        "---\nverdict: approve\nreviewer: github-actions\n---\n# Bot review\n", encoding="utf-8"
    )

    step = next(s for s in _auto_review_steps() if s.get("name") == "Commit and push review file")
    env = {**os.environ, "PR_NUMBER": "7", "GITHUB_HEAD_REF": branch}
    proc = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=bot, env=env, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "already carries pull_requests/pr-7-review.md" in proc.stdout

    # Origin still has the author's review, not overwritten by the bot.
    remote_review = subprocess.check_output(
        ["git", "--git-dir", str(origin), "show", f"{branch}:pull_requests/pr-7-review.md"], text=True
    )
    assert remote_review == author_review


def test_push_step_skips_stale_review_when_branch_moved_without_review(tmp_path):
    """#833: if the author pushed a newer code commit while auto-review ran on an older SHA,
    the stale job exits 0 without pushing its outdated review on top of the newer commit
    (leaving the newer synchronize workflow run to scan and review the new commit)."""
    import os
    import subprocess

    origin, author, bot, branch = _init_race_repos(tmp_path)
    git_a = ["git", "-c", "user.name=author", "-c", "user.email=a@t", "-C", str(author)]
    (author / "app.py").write_text("v = 2\n", encoding="utf-8")
    subprocess.run([*git_a, "add", "app.py"], check=True)
    subprocess.run([*git_a, "commit", "-qm", "fix: follow-up"], check=True)
    subprocess.run([*git_a, "push", "-q", "origin", branch], check=True)
    newer_sha = subprocess.check_output([*git_a, "rev-parse", "HEAD"], text=True).strip()

    (bot / "pull_requests").mkdir()
    bot_review = "---\nverdict: approve\nreviewer: github-actions\n---\n# Bot review\n"
    (bot / "pull_requests" / "pr-7-review.md").write_text(bot_review, encoding="utf-8")

    step = next(s for s in _auto_review_steps() if s.get("name") == "Commit and push review file")
    env = {**os.environ, "PR_NUMBER": "7", "GITHUB_HEAD_REF": branch}
    proc = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=bot, env=env, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "leaving review to the newer workflow run" in proc.stdout

    # Origin stays at the author's newer commit; no stale bot review was rebased onto it.
    remote_sha = subprocess.check_output(["git", "--git-dir", str(origin), "rev-parse", branch], text=True).strip()
    assert remote_sha == newer_sha


def test_push_step_fails_loudly_when_push_rejected_without_branch_moving(tmp_path):
    """#833: a non-race push failure (e.g. bad token or branch protection, where the remote
    branch did not move) must still exit non-zero rather than silently succeeding."""
    import os
    import stat
    import subprocess

    origin, _author, bot, branch = _init_race_repos(tmp_path)
    hook = origin / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho 'permission denied' >&2\nexit 1\n", encoding="utf-8")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)

    (bot / "pull_requests").mkdir()
    (bot / "pull_requests" / "pr-7-review.md").write_text(
        "---\nverdict: approve\nreviewer: github-actions\n---\n# Bot review\n", encoding="utf-8"
    )

    step = next(s for s in _auto_review_steps() if s.get("name") == "Commit and push review file")
    env = {**os.environ, "PR_NUMBER": "7", "GITHUB_HEAD_REF": branch}
    proc = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=bot, env=env, capture_output=True, text=True, check=False)
    assert proc.returncode != 0
    assert "did not move" in proc.stdout
