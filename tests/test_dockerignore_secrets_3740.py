"""No secret or Terraform state file may reach the Docker build context (#3740).

``Dockerfile`` runs ``COPY . .``, so ``.dockerignore`` is all that keeps local secrets out of the image. The matcher
below follows Docker's rules: patterns are anchored at the context root, ``**`` spans folders, a matched folder takes
everything under it, and the last matching pattern wins.
"""

import re
from pathlib import Path

import pytest

DOCKERIGNORE = Path(__file__).resolve().parents[1] / ".dockerignore"


def _to_regex(pattern: str) -> re.Pattern[str]:
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        elif pattern[i] == "[":
            end = pattern.index("]", i)
            out, i = out + pattern[i : end + 1], end + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + "(?:/.*)?")


def _is_ignored(path: str) -> bool:
    ignored = False
    for raw in DOCKERIGNORE.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        keep = line.startswith("!")
        if _to_regex(line.lstrip("!").strip("/")).fullmatch(path):
            ignored = not keep
    return ignored


@pytest.mark.parametrize(
    "path",
    [
        ".env",
        ".env.local",
        ".env.bak.20261201",
        "infra/azure/.env",
        "apps/rag-chat-app/.env",
        "web_app/.env.production",
        "infra/azure/terraform.tfstate",
        "infra/azure/services/terraform.tfstate.1797301690.backup",
        "elsewhere/terraform.tfstate",
        "elsewhere/terraform.tfstate.backup",
        "elsewhere/.terraform/providers/x",
        "youtube_cookies.txt",
        "packages/scrapers/youtube_cookies.txt",
        "eboard_cookies.json",
        "config/server.key",
        "config/server.pem",
    ],
)
def test_secret_files_stay_out_of_the_image(path: str) -> None:
    assert _is_ignored(path)


@pytest.mark.parametrize(
    "path",
    [
        ".env.example",
        "web_app/.env.example",
        "requirements.txt",
        "api/main.py",
        "web_app/package.json",
        "web_docs/package.json",
        ".huggingface/nginx.conf",
        ".huggingface/start.sh",
    ],
)
def test_files_the_image_needs_are_kept(path: str) -> None:
    assert not _is_ignored(path)
