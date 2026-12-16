"""The dev copy of the public site on Azure Container Apps (#3843).

Terraform (``infra/azure/services/dev_site.tf``) describes the app. This module does the steps around it:

    python -m hosting.azure.dev_site prepare   # the dev database branch, and the app's secrets in Key Vault
    python -m hosting.azure.dev_site build     # build the site image on this machine
    python -m hosting.azure.dev_site push      # send the image to the registry
    python -m hosting.azure.dev_site ship      # put the pushed image on the dev site

``make deploy-dev-site`` runs them in order around Terraform. The owner runs it (AGENTS.md, "Cloud infrastructure").

- The dev site reads the Lakebase branch ``dev``, a copy-on-write branch of ``production``. Nothing here writes to
  ``production`` and nothing here deletes anything. ``prepare`` can run again: it keeps a branch that exists.
- Secret values come from the local ``.env``, except the sign-in key, which is new and made once. They reach ``az`` on
  standard input, so they never appear in a command line or a log.
"""

from __future__ import annotations

import argparse
import json
import secrets
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from loguru import logger

PROJECT = "projects/opennav-prod"
SOURCE_BRANCH = f"{PROJECT}/branches/production"
DEV_BRANCH = f"{PROJECT}/branches/dev"
PROFILE = "opennav-prod"
REGISTRY = "cropennavprodeus001"
REPOSITORY = f"{REGISTRY}.azurecr.io/open-navigator"
VAULT = "kv-opennav-prod-eus-001"
RESOURCE_GROUP = "rg-opennav-services-prod-eastus-001"
APP = "ca-opennav-nonprod-eastus-001"

# Key Vault secret => the local .env setting it is copied from.
COPIED_SECRETS = {
    "dev-site-admin-emails": "ADMIN_EMAILS",
    "dev-site-google-client-id": "GOOGLE_CLIENT_ID",
    "dev-site-google-client-secret": "GOOGLE_CLIENT_SECRET",
}
DATABASE_SECRET = "dev-site-database-url"
SIGNING_SECRET = "dev-site-jwt-secret-key"

# The branch's compute: the smallest size, asleep after five idle minutes.
ENDPOINT_SPEC = {
    "endpoint_type": "ENDPOINT_TYPE_READ_WRITE",
    "autoscaling_limit_min_cu": 0.5,
    "autoscaling_limit_max_cu": 1,
    "suspend_timeout_duration": "300s",
}

Run = Callable[..., str]


class StepFailed(RuntimeError):
    """A step can't go on. The message never holds a secret value."""


def run(args: list[str], *, stdin: str | None = None, stream: bool = False, cwd: Path | None = None) -> str:
    """Run a command and return what it printed. ``stream`` shows its output instead."""
    pipe = None if stream else subprocess.PIPE
    done = subprocess.run(args, input=stdin, text=True, check=False, cwd=cwd, stdout=pipe, stderr=pipe)
    if done.returncode != 0:
        detail = (done.stderr or "").strip()[-600:]
        raise StepFailed(f"{' '.join(args[:4])} failed ({done.returncode}) {detail}".strip())
    return done.stdout or ""


def _databricks(run_: Run, *args: str) -> Any:
    return json.loads(run_(["databricks", "postgres", *args, "--profile", PROFILE, "-o", "json"]) or "null")


def dev_database_host(run_: Run = run) -> str:
    """The dev branch's database host. Makes the branch and its compute if they don't exist yet."""
    names = {b["name"] for b in _databricks(run_, "list-branches", PROJECT) or []}
    if DEV_BRANCH not in names:
        logger.info("Creating the dev database branch, a copy-on-write copy of production")
        spec = {"spec": {"source_branch": SOURCE_BRANCH, "no_expiry": True}}
        _databricks(run_, "create-branch", PROJECT, "dev", "--json", json.dumps(spec))
    endpoints = _databricks(run_, "list-endpoints", DEV_BRANCH) or []
    if not endpoints:
        _databricks(run_, "create-endpoint", DEV_BRANCH, "primary", "--json", json.dumps({"spec": ENDPOINT_SPEC}))
        endpoints = _databricks(run_, "list-endpoints", DEV_BRANCH) or []
    for endpoint in endpoints:
        if host := endpoint.get("status", {}).get("hosts", {}).get("host"):
            return host
    raise StepFailed("the dev branch has no database host yet; run prepare again in a minute")


def with_host(url: str, host: str) -> str:
    """``url`` pointed at another host. The login, port, database and options stay."""
    parts = urlsplit(url)
    if not parts.hostname or parts.password is None:
        raise StepFailed("LAKEBASE_DATABASE_URL has no host or no password")
    login = parts.netloc.rpartition("@")[0]
    port = f":{parts.port}" if parts.port else ""
    return urlunsplit(parts._replace(netloc=f"{login}@{host}{port}"))


def _set_secret(run_: Run, name: str, value: str) -> None:
    run_(
        ["az", "keyvault", "secret", "set", "--vault-name", VAULT, "--name", name, "--file", "/dev/stdin",
         "--encoding", "utf-8", "--query", "name", "-o", "tsv"],
        stdin=value,
    )
    logger.info("Key Vault: {} saved", name)


def prepare(env: dict[str, str], run_: Run = run) -> None:
    """Make the dev database branch and save the app's five secrets. Safe to run again."""
    missing = [k for k in ("LAKEBASE_DATABASE_URL", *COPIED_SECRETS.values()) if not env.get(k, "").strip()]
    if missing:
        raise StepFailed(f"missing from .env: {', '.join(missing)}")

    live_url = env["LAKEBASE_DATABASE_URL"].strip()
    url = with_host(live_url, dev_database_host(run_))
    if urlsplit(url).hostname == urlsplit(live_url).hostname:
        raise StepFailed("the dev branch came back with the live database's host, so nothing was saved")

    listed = run_(["az", "keyvault", "secret", "list", "--vault-name", VAULT, "--query", "[].name", "-o", "tsv"])
    _set_secret(run_, DATABASE_SECRET, url)
    for name, key in COPIED_SECRETS.items():
        _set_secret(run_, name, env[key].strip())
    if SIGNING_SECRET not in listed.split():  # kept once made, so a second run doesn't sign everyone out
        _set_secret(run_, SIGNING_SECRET, secrets.token_urlsafe(48))
    logger.success("The dev database and secrets are ready")


def repo_root() -> Path:
    return Path(run(["git", "rev-parse", "--show-toplevel"]).strip())


def image_tag(root: Path) -> str:
    return run(["git", "-C", str(root), "rev-parse", "--short=9", "HEAD"]).strip()


def build(root: Path) -> str:
    """Build the live site's image from this checkout's last commit.

    It builds from a clean export, so nothing uncommitted or private in the checkout (cookies, logs, backups) can end up
    in the image. The map files aren't in git; they are the one thing added, from this machine (#1189).
    """
    maps = root / "web_app" / "public" / "data"
    if not (maps / "census-map").is_dir():
        raise StepFailed("web_app/public/data has no census map files, so the maps would be blank (#1189)")
    tag = image_tag(root)
    workspace = Path.home() / ".cache" / "open-navigator"
    workspace.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dev-site-", dir=workspace) as tmp:
        archive, source = Path(tmp) / "source.tar", Path(tmp) / "source"
        run(["git", "-C", str(root), "archive", "--output", str(archive), tag])
        source.mkdir()
        run(["tar", "-xf", str(archive), "-C", str(source)])
        shutil.copytree(maps, source / "web_app" / "public" / "data", dirs_exist_ok=True)
        # The host's network: behind the VPN, Docker's own sends packets too big to get through, and downloads stall.
        run(
            ["docker", "build", "--network", "host", "-f", "Dockerfile.huggingface",
             "--build-arg", f"APP_VERSION=dev-{tag}", "--build-arg", f"APP_COMMIT={tag}",
             "-t", f"{REPOSITORY}:{tag}", "-t", f"{REPOSITORY}:dev", "."],
            stream=True, cwd=source,
        )
    return tag


def push(tag: str) -> None:
    run(["az", "acr", "login", "-n", REGISTRY], stream=True)
    for name in (tag, "dev"):
        run(["docker", "push", f"{REPOSITORY}:{name}"], stream=True)


def ship(tag: str) -> None:
    """Put a pushed image on the running dev site. Changes the image and nothing else."""
    run(
        ["az", "containerapp", "update", "-n", APP, "-g", RESOURCE_GROUP, "--image", f"{REPOSITORY}:{tag}",
         "--query", "properties.latestRevisionName", "-o", "tsv"],
        stream=True,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The dev copy of the public site on Azure (#3843).")
    parser.add_argument("step", choices=["prepare", "build", "push", "ship"])
    parser.add_argument("--tag", help="image tag for push and ship (default: this checkout's commit)")
    args = parser.parse_args(argv)
    try:
        root = repo_root()
        if args.step == "prepare":
            from dotenv import dotenv_values

            prepare({k: v or "" for k, v in dotenv_values(root / ".env").items()})
        elif args.step == "build":
            logger.success("Built {}:{}", REPOSITORY, build(root))
        else:
            tag = args.tag or image_tag(root)
            (push if args.step == "push" else ship)(tag)
            logger.success("{} finished for {}", args.step, tag)
    except StepFailed as err:
        logger.error("{}", err)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
