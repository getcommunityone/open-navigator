"""The dev copy of the public site (#3843): its database is never the live one, and no secret is printed or committed."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from hosting.azure import dev_site

ROOT = Path(__file__).resolve().parents[3]
TF = (ROOT / "infra" / "azure" / "services" / "dev_site.tf").read_text()
LIVE_HOST = "ep-live.example.test"
DEV_HOST = "ep-dev.example.test"
ENV = {
    "LAKEBASE_DATABASE_URL": f"postgresql://api:p%40ss@{LIVE_HOST}:5432/open_navigator?sslmode=require",
    "ADMIN_EMAILS": "admin@example.test",
    "GOOGLE_CLIENT_ID": "gid-5521.example.test",
    "GOOGLE_CLIENT_SECRET": "gsecret-7744",
}


class FakeCloud:
    """Answers the databricks and az commands, and records what was asked."""

    def __init__(self, *, branches=("production",), host=DEV_HOST, secrets=()):
        self.branches, self.host, self.secrets = list(branches), host, dict.fromkeys(secrets, "old")
        self.endpoint = "dev" in self.branches
        self.calls: list[list[str]] = []

    def __call__(self, args, *, stdin=None, **_):
        self.calls.append(args)
        verb = args[2]
        if verb == "list-branches":
            return json.dumps([{"name": f"{dev_site.PROJECT}/branches/{b}"} for b in self.branches])
        if verb == "create-branch":
            self.branches.append(args[4])
            return "{}"
        if verb == "list-endpoints":
            return json.dumps([{"status": {"hosts": {"host": self.host}}}] if self.endpoint else [])
        if verb == "create-endpoint":
            self.endpoint = True
            return "{}"
        if args[:4] == ["az", "keyvault", "secret", "list"]:
            return "\n".join(self.secrets)
        if args[:4] == ["az", "keyvault", "secret", "set"]:
            self.secrets[args[args.index("--name") + 1]] = stdin
            return ""
        raise AssertionError(f"unexpected command: {args}")

    def verbs(self):
        return [c[2] for c in self.calls if c[0] == "databricks"]


def test_prepare_makes_the_branch_and_points_the_site_at_it():
    cloud = FakeCloud()
    dev_site.prepare(ENV, cloud)
    assert cloud.secrets["dev-site-database-url"] == (
        f"postgresql://api:p%40ss@{DEV_HOST}:5432/open_navigator?sslmode=require"
    )
    create = next(c for c in cloud.calls if c[2] == "create-branch")
    assert json.loads(create[create.index("--json") + 1])["spec"]["source_branch"].endswith("/branches/production")
    assert set(cloud.secrets) == set(re.findall(r'"(dev-site-[a-z-]+)"\s*=', TF))


def test_a_second_run_keeps_the_branch_and_the_sign_in_key():
    cloud = FakeCloud(branches=("production", "dev"), secrets=("dev-site-jwt-secret-key",))
    dev_site.prepare(ENV, cloud)
    assert "create-branch" not in cloud.verbs() and "create-endpoint" not in cloud.verbs()
    assert cloud.secrets["dev-site-jwt-secret-key"] == "old"


def test_it_stops_when_the_branch_has_the_live_host():
    cloud = FakeCloud(branches=("production", "dev"), host=LIVE_HOST)
    with pytest.raises(dev_site.StepFailed, match="live database"):
        dev_site.prepare(ENV, cloud)
    assert cloud.secrets == {}


def test_a_missing_setting_stops_before_anything_is_made():
    cloud = FakeCloud()
    with pytest.raises(dev_site.StepFailed, match="GOOGLE_CLIENT_ID"):
        dev_site.prepare({**ENV, "GOOGLE_CLIENT_ID": " "}, cloud)
    assert cloud.calls == []


def test_no_secret_value_is_in_a_command_line():
    cloud = FakeCloud()
    dev_site.prepare(ENV, cloud)
    typed = " ".join(part for call in cloud.calls for part in call)
    for value in (*ENV.values(), cloud.secrets["dev-site-jwt-secret-key"], "p%40ss"):
        assert value not in typed


def _built(tmp_path: Path, monkeypatch) -> tuple[list[list[str]], dict[str, str]]:
    """Run ``build`` on a small checkout and return its commands and the files it would send."""
    root = tmp_path / "checkout"
    maps = root / "web_app" / "public" / "data" / "census-map"
    maps.mkdir(parents=True)
    (maps / "us.json").write_text("{}")
    (root / "cookies.txt").write_text("private")
    (root / "Dockerfile.huggingface").write_text("FROM scratch")
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.test"]
    for step in (["init", "-q"], ["add", "Dockerfile.huggingface"], ["commit", "-q", "--no-verify", "-m", "one"]):
        subprocess.run([*git, *step], check=True, capture_output=True)
    monkeypatch.setattr(dev_site.Path, "home", lambda: tmp_path)
    calls, sent = [], {}

    def fake(args, *, cwd=None, **_):
        if args[0] != "az":
            return dev_site.run(args)
        calls.append(args)
        sent.update({str(f.relative_to(cwd)): f.read_text() for f in cwd.rglob("*") if f.is_file()})
        return ""

    calls.append([dev_site.build(root, fake)])
    return calls, sent


def test_the_registry_builds_the_image_from_the_source(tmp_path, monkeypatch):
    """#4011: the finished image is too big to send from the owner's machine."""
    (command, (tag,)), sent = _built(tmp_path, monkeypatch)
    assert command[:5] == ["az", "acr", "run", "-r", dev_site.REGISTRY]
    steps = yaml.safe_load(sent[dev_site.BUILD_FILE])["steps"]
    assert "DOCKER_BUILDKIT=1" in steps[0]["env"] and "-f Dockerfile.huggingface" in steps[0]["build"]
    assert steps[1]["push"] == [f"{{{{.Run.Registry}}}}/open-navigator:{t}" for t in (tag, "dev")]
    assert all(image in steps[0]["build"] for image in steps[1]["push"])


def test_only_committed_files_and_the_maps_are_sent(tmp_path, monkeypatch):
    _, sent = _built(tmp_path, monkeypatch)
    assert set(sent) == {"Dockerfile.huggingface", "web_app/public/data/census-map/us.json", dev_site.BUILD_FILE}


def test_the_site_changes_only_after_its_image_is_built():
    steps = (ROOT / "Makefile").read_text().split("\ndeploy-dev-site:\n")[1].split("\n\n")[0]
    order = ["prepare", "dev_site_pull", "$(DEV_SITE) build", "_azure_cli_tf,apply)", "$(DEV_SITE) update"]
    assert [steps.index(s) for s in order] == sorted(steps.index(s) for s in order)


def test_nothing_is_deleted_or_reset():
    source = Path(dev_site.__file__).read_text()
    for verb in ("delete-", "reset-branch", '"delete"', '"purge"'):
        assert verb not in source


def test_the_app_stops_when_idle_and_no_probe_touches_the_database():
    assert re.search(r"min_replicas\s*=\s*0\b", TF) and re.search(r"max_replicas\s*=\s*1\b", TF)
    assert set(re.findall(r'\bpath\s*=\s*"([^"]+)"', TF)) == {"/api/health"}
    for switch in ("BATCH_JOBS_ALLOW_LAUNCH", "DEPLOYMENTS_ALLOW_LAUNCH", "SOURCES_ALLOW_LAUNCH"):
        assert re.search(rf'{switch}\s*=\s*"0"', TF)


def test_names_match_the_terraform():
    assert f'"{dev_site.APP}"' in TF
    assert f'"{dev_site.REGISTRY}"' in (ROOT / "infra" / "azure" / "services" / "main.tf").read_text()


def test_the_script_and_the_terraform_name_the_same_secrets():
    """#4086: every Key Vault secret the script writes is one the Container App reads, under the same setting, and back."""
    block = TF[TF.index("dev_site_secrets = {") : TF.index("}", TF.index("dev_site_secrets = {"))]
    in_tf = dict(re.findall(r'"([a-z0-9-]+)"\s*=\s*"([A-Z0-9_]+)"', block))
    written = {**dev_site.COPIED_SECRETS, dev_site.DATABASE_SECRET: "NEON_DATABASE_URL", dev_site.SIGNING_SECRET: "JWT_SECRET_KEY"}
    assert in_tf == written


def _run_noindex(tmp_path: Path, value: str) -> tuple[str, str]:
    """Run only the SITE_NOINDEX part of start.sh on a copy of the real nginx.conf."""
    script = (ROOT / ".huggingface" / "start.sh").read_text()
    block = script[script.index('if [ "${SITE_NOINDEX:-}" = "1" ]') : script.index("# Test nginx configuration")]
    conf = tmp_path / "nginx.conf"
    shutil.copy(ROOT / ".huggingface" / "nginx.conf", conf)
    (tmp_path / "robots.txt").write_text("live rules\n")
    env = {"PATH": "/usr/bin:/bin", "SITE_NOINDEX": value, "NGINX_CONF": str(conf), "SITE_STATIC_ROOT": str(tmp_path)}
    for _ in range(2):  # a restarted container runs it again
        subprocess.run(["bash", "-euc", block], env=env, check=True, capture_output=True)
    return conf.read_text(), (tmp_path / "robots.txt").read_text()


def test_the_dev_site_tells_search_engines_to_stay_away(tmp_path):
    conf, robots = _run_noindex(tmp_path, "1")
    assert robots == "User-agent: *\nDisallow: /\n"
    server, spa = conf.index("server {"), conf.index("location @spa {")
    assert "X-Robots-Tag" in conf[server : conf.index("if ($blocked_ip)")]
    assert "X-Robots-Tag" in conf[spa : conf.index("location @spa_static")]
    original = (ROOT / ".huggingface" / "nginx.conf").read_text()
    kept = [line for line in conf.splitlines() if "X-Robots-Tag" not in line]
    assert kept == original.rstrip("\n").splitlines()


def test_the_live_site_is_unchanged(tmp_path):
    conf, robots = _run_noindex(tmp_path, "")
    assert conf == (ROOT / ".huggingface" / "nginx.conf").read_text()
    assert robots == "live rules\n"
