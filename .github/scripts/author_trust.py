"""Trusted author gate (#4510): only the owner, org members, collaborators and bots get a pull request merged.

A pull request from anyone else fails this check until a trusted approver (the owner) adds the `external-approved`
label. The workflow runs on `pull_request_target`, from the base branch's copy of this file, and never checks out
the pull request's code, so a fork can't edit the gate to pass.

Run by .github/workflows/author-trust.yml; it reads the event and asks the GitHub API who added the label.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request

TRUSTED_ASSOCIATIONS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})
APPROVAL_LABEL = "external-approved"


def decide(
    author_association: str,
    author_type: str,
    label_adders: list[str],
    approvers: set[str],
    author_login: str = "",
) -> tuple[bool, str]:
    """Return (ok, reason). `label_adders` are the logins that added `external-approved`, oldest first.

    A trusted approver is a trusted author too (#4591): GitHub reports the owner as CONTRIBUTOR on the org's pull
    requests while their org membership is private, so the association alone would fail the owner's own PRs.
    """
    if (author_association or "").upper() in TRUSTED_ASSOCIATIONS:
        return True, f"author is {author_association.upper()}"
    if author_login and author_login.lower() in {a.lower() for a in approvers}:
        return True, "author is a trusted approver"
    if (author_type or "").lower() == "bot":
        return True, "author is a bot account"
    trusted = [
        who for who in label_adders if who.lower() in {a.lower() for a in approvers}
    ]
    if trusted:
        return (
            True,
            f"outside author, approved by a trusted approver with '{APPROVAL_LABEL}'",
        )
    if label_adders:
        return False, (
            f"outside author ({author_association}); '{APPROVAL_LABEL}' was added by someone "
            "who is not a trusted approver"
        )
    return False, (
        f"outside author ({author_association}). Only the owner merges outside contributions: "
        f"the owner adds the '{APPROVAL_LABEL}' label after reviewing it (AGENTS.md, #4510)"
    )


def _label_adders(repo: str, number: int) -> list[str]:
    """Logins that added the approval label, from the issue's timeline events (oldest first).

    The token is read here and only goes into the request header; nothing derived from it is returned or printed.
    """
    auth = {"Authorization": "Bearer " + os.environ["GH_TOKEN"]}
    adders: list[str] = []
    page = 1
    while True:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/issues/{number}/events?per_page=100&page={page}",
            headers={
                **auth,
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            events = json.load(resp)
        for ev in events:
            if (
                ev.get("event") == "labeled"
                and (ev.get("label") or {}).get("name") == APPROVAL_LABEL
            ):
                adders.append((ev.get("actor") or {}).get("login", ""))
            if (
                ev.get("event") == "unlabeled"
                and (ev.get("label") or {}).get("name") == APPROVAL_LABEL
            ):
                adders = []
        if len(events) < 100:
            return adders
        page += 1


def main() -> int:
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as fh:
        event = json.load(fh)
    pr = event["pull_request"]
    approvers = {
        a.strip()
        for a in os.environ.get("TRUSTED_APPROVERS", "").split(",")
        if a.strip()
    }
    association = pr.get("author_association", "")
    author_type = (pr.get("user") or {}).get("type", "")
    author_login = (pr.get("user") or {}).get("login", "")
    ok, reason = decide(association, author_type, [], approvers, author_login)
    if not ok:
        adders = _label_adders(os.environ["GITHUB_REPOSITORY"], int(pr["number"]))
        ok, reason = decide(association, author_type, adders, approvers, author_login)
    print(("PASS: " if ok else "FAIL: ") + reason)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
