"""Keep Google Analytics' key events in step with the site's own list (#4101).

The list is ``KeyEvent`` in ``web_app/src/lib/analytics.ts``, plus the events our server sends. This finds the GA4 property
that holds our measurement id, compares, creates what is missing, and unmarks the names in ``RETIRED_EVENTS`` (#4121). It
touches no other key event, and unmarking one keeps the data GA collected for it.
Setup and the 30-event limit: web_docs/docs/development/analytics-events.md.

  ``python -m hosting.analytics.key_events``           (compare only)
  ``python -m hosting.analytics.key_events --apply``   (make the changes)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from loguru import logger

API = "https://analyticsadmin.googleapis.com/v1beta"
SCOPE = "https://www.googleapis.com/auth/analytics.edit"
MEASUREMENT_ID = "G-5EQV815915"
#: GA4's limit for a standard property.
MAX_KEY_EVENTS = 30
#: Key events GA adds itself. They count toward the limit.
GOOGLE_EVENTS = ("purchase",)
EVENTS_FILE = (
    Path(__file__).resolve().parents[5] / "web_app" / "src" / "lib" / "analytics.ts"
)
#: Key events our server sends, so they aren't in the web app's list.
SERVER_EVENTS = ("donation_completed",)
#: Key events the site sent under their own names until #4121 grouped them. Never reuse one for something else.
_RETIRED_KINDS = (
    "local_gov_meeting",
    "local_shelter_meeting",
    "public_hearing",
    "comment_deadline",
    "state_bill_action",
    "nonprofit_event",
    "conference",
)
RETIRED_EVENTS = (
    *(f"{verb}_{kind}" for kind in _RETIRED_KINDS for verb in ("add", "share")),
    "call_representative",
    "email_representative",
    "share_representative",
    "contact_shelter",
    "share_shelter",
    "call_health_center",
    "share_health_center",
    "add_to_home_screen",
    "add_ai_assistant",
    "ask_city",
    "city_reply_sent",
    "send_text",
    "subscribe",
)
#: The event parameters reports break down by (parameter, name shown in GA).
DIMENSIONS = (
    ("content_type", "Content type"),
    ("topic", "Topic"),
    ("state_code", "State code"),
    ("level", "Level"),
    ("method", "Method"),
    ("record_type", "Page type"),
    ("action_type", "Action type"),
)

#: (method, path, body) -> the parsed answer.
Call = Callable[[str, str, dict[str, Any] | None], dict[str, Any]]


class SyncError(RuntimeError):
    """Something the person running this has to fix."""


def site_key_events(source: str) -> list[str]:
    """The names in ``KeyEvent``, with any union it includes, then the server's own."""

    def names(type_name: str) -> list[str]:
        m = re.search(
            rf"^export type {type_name} =\n((?:[ \t]+(?:\||/?\*).*\n)+)",
            source,
            re.MULTILINE,
        )
        if not m:
            raise SyncError(f"could not find the type {type_name} in the events file")
        out: list[str] = []
        for line in m.group(1).splitlines():
            if literal := re.fullmatch(
                r"\s*\|\s*'([a-z][a-z0-9_]{0,39})'\s*(?://.*)?", line
            ):
                out.append(literal.group(1))
            elif ref := re.fullmatch(r"\s*\|\s*([A-Z]\w+)\s*", line):
                out += names(ref.group(1))
            elif line.lstrip().startswith("|"):  # never skip a member we can't read
                raise SyncError(
                    f"could not read this line of {type_name}: {line.strip()}"
                )
        return out

    return list(dict.fromkeys([*names("KeyEvent"), *SERVER_EVENTS]))


def _token(service_account: str) -> str:
    """A short-lived token for the service account, from the gcloud sign-in on this machine."""
    cmd = [
        "gcloud",
        "auth",
        "print-access-token",
        f"--impersonate-service-account={service_account}",
        f"--scopes={SCOPE}",
    ]
    # Off a Google server, gcloud's check for one can wait minutes on a name that doesn't exist (#4119).
    env = {**os.environ, "CLOUDSDK_CORE_CHECK_GCE_METADATA": "false"}
    try:
        done = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60, check=False, env=env
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SyncError(f"gcloud could not be run ({type(exc).__name__})") from exc
    if done.returncode or not done.stdout.strip():
        raise SyncError(
            f"gcloud gave no token for {service_account}: {done.stderr.strip()[-300:]}"
        )
    return done.stdout.strip()


def api(token: str) -> Call:
    def call(
        method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        req = urllib.request.Request(
            f"{API}/{path}",
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return json.load(res)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            try:
                detail = json.loads(detail)["error"]["message"]
            except (ValueError, KeyError, TypeError):
                pass
            raise SyncError(
                f"Google Analytics answered {exc.code} to {method} {path}: {detail[:300]}"
            ) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise SyncError(f"Google Analytics could not be reached: {exc}") from exc

    return call


def _all(call: Call, path: str, key: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    page = ""
    while True:
        answer = call(
            "GET",
            f"{path}?pageSize=200"
            + (f"&pageToken={urllib.parse.quote(page)}" if page else ""),
            None,
        )
        rows += answer.get(key, [])
        page = answer.get("nextPageToken", "")
        if not page:
            return rows


def find_property(call: Call, measurement_id: str) -> str:
    """The property (``properties/123``) whose web stream has this measurement id."""
    for account in _all(call, "accountSummaries", "accountSummaries"):
        for prop in account.get("propertySummaries", []):
            for stream in _all(call, f"{prop['property']}/dataStreams", "dataStreams"):
                if (
                    stream.get("webStreamData", {}).get("measurementId")
                    == measurement_id
                ):
                    return prop["property"]
    raise SyncError(
        f"no property with the stream {measurement_id} is shared with this service account"
    )


def sync(
    call: Call, wanted: list[str], measurement_id: str, *, apply: bool
) -> tuple[list[str], list[str], list[str]]:
    """Unmark retired key events, then create the missing ones and the missing dimensions (or only list them all).

    Returns the missing key events, the retired ones still marked, and the missing dimensions."""
    prop = find_property(call, measurement_id)
    held = {e["eventName"]: e for e in _all(call, f"{prop}/keyEvents", "keyEvents")}
    retired = [e for e in held if e in RETIRED_EVENTS and e not in wanted]
    dims = {
        d["parameterName"]
        for d in _all(call, f"{prop}/customDimensions", "customDimensions")
        if d.get("scope") == "EVENT"
    }
    missing = [e for e in wanted if e not in held]
    missing_dims = [(p, label) for p, label in DIMENSIONS if p not in dims]
    if extra := sorted(set(held) - set(wanted) - set(retired)):
        logger.info(
            "In Google Analytics but not in the site's list (left alone): {}",
            ", ".join(extra),
        )
    total = len(held) - len(retired) + len(missing)
    logger.info(
        "{}: {} key events now, {} retired, {} missing, {} of {} after",
        prop,
        len(held),
        len(retired),
        len(missing),
        total,
        MAX_KEY_EVENTS,
    )
    if total > MAX_KEY_EVENTS:
        raise SyncError(
            f"this would make {total} key events and Google allows {MAX_KEY_EVENTS}, so nothing was changed. Missing: "
            f"{', '.join(missing)}. Unmark one in Google Analytics, or reuse an event name with a new content_type."
        )
    for name in retired:  # first, to make room
        if apply:
            call("DELETE", held[name]["name"], None)
        logger.info("{} key event {}", "Unmarked" if apply else "Retired", name)
    for name in missing:
        if apply:
            call(
                "POST",
                f"{prop}/keyEvents",
                {"eventName": name, "countingMethod": "ONCE_PER_EVENT"},
            )
        logger.info("{} key event {}", "Added" if apply else "Missing", name)
    for param, label in missing_dims:
        if apply:
            call(
                "POST",
                f"{prop}/customDimensions",
                {"parameterName": param, "displayName": label, "scope": "EVENT"},
            )
        logger.info("{} custom dimension {}", "Added" if apply else "Missing", param)
    return missing, retired, [p for p, _ in missing_dims]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "--apply",
        action="store_true",
        help="make the changes (default: only list them)",
    )
    p.add_argument("--events-file", type=Path, default=EVENTS_FILE)
    p.add_argument(
        "--measurement-id",
        default=os.environ.get("GA_MEASUREMENT_ID") or MEASUREMENT_ID,
    )
    a = p.parse_args(argv)
    account = os.environ.get("GA_ADMIN_SERVICE_ACCOUNT", "").strip()
    try:
        wanted = site_key_events(a.events_file.read_text(encoding="utf-8"))
        if not account:
            raise SyncError(
                "GA_ADMIN_SERVICE_ACCOUNT is not set (setup: web_docs/docs/development/analytics-events.md)"
            )
        missing, retired, dims = sync(
            api(_token(account)), wanted, a.measurement_id, apply=a.apply
        )
    except (SyncError, OSError) as exc:
        logger.error("{}", exc)
        return 1
    if not missing and not retired and not dims:
        logger.success("Google Analytics has all {} key events", len(wanted))
    elif a.apply:
        logger.success(
            "Added {} key events and {} custom dimensions, unmarked {} key events",
            len(missing),
            len(dims),
            len(retired),
        )
    else:
        logger.info(
            "Nothing was changed. Run again with --apply to make these changes."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
