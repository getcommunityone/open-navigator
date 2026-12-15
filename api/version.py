"""The product version the API reports (#3594, web_docs/docs/development/release-process.md).

The git tag is the single source of truth. The deploy reads the tag it ships (`git describe --tags --always`) and bakes
it into the image as `APP_VERSION`, with the short commit as `APP_COMMIT`. A build that isn't from a tag reports what it
is (`v1.0.0-12-gabc1234`); a local run reports `dev`. Nothing here makes up a number.
"""

from __future__ import annotations

import os

#: What a run with no baked-in version reports: a local or untagged build.
DEV_VERSION = "dev"


def app_version() -> str:
    """`APP_VERSION` as the deploy baked it, or ``"dev"`` when it is unset or blank."""
    return (os.environ.get("APP_VERSION") or "").strip() or DEV_VERSION


def app_commit() -> str | None:
    """`APP_COMMIT` (the short sha the build came from), or None when it is unset or blank."""
    return (os.environ.get("APP_COMMIT") or "").strip() or None
