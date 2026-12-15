"""Turn a Terraform plan into plain words the owner can approve (#3754, #3699).

Reads the JSON that ``terraform show -json tfplan`` prints and writes:

- ``summary.md``: a one-line count, then one table row per resource change. Replace (delete then create) and destroy
  come first, marked 🔴, each with what it loses. The workflow puts this in the job summary and on the PR.
- ``summary.json``: the same facts for the "Cloud changes" admin screen in agile-navigator.

AGENTS.md, "Cloud infrastructure": before the owner applies, every resource the plan creates, changes, replaces or
destroys is listed in plain words, and each replace or destroy says what it loses. "Replace" means delete and create.

Usage::

    python -m hosting.azure.terraform_plan_summary plan.json --markdown summary.md --json summary.json \\
        --commit "$GITHUB_SHA" --state-backend local
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from loguru import logger

SCHEMA_VERSION = 1

# The marker lets the workflow find and update its own PR comment instead of adding a new one per push.
COMMENT_MARKER = "<!-- terraform-plan-summary -->"

# Plain words per action, in the order the count line and the table use.
ACTION_LABELS: dict[str, str] = {
    "replace": "replace = delete then create",
    "destroy": "destroy",
    "create": "create",
    "update": "update in place",
    "import": "import into state (nothing changes in Azure)",
    "forget": "forget = leave Terraform's state (nothing in Azure is deleted)",
}
COUNT_LABELS: dict[str, str] = {
    "create": "create",
    "update": "update in place",
    "replace": "replace",
    "destroy": "destroy",
}
DANGEROUS = ("replace", "destroy")
# Imports and forgets change what Terraform manages though nothing in Azure changes. They are counted after the four
# the owner asked for, and only when there are any.
EXTRA_COUNT_LABELS: dict[str, str] = {"import": "import", "forget": "forget"}
ORDER = {"replace": 0, "destroy": 1, "forget": 2, "import": 3, "create": 4, "update": 5}

# What deleting a resource of this type loses, in plain words. A replace deletes first, so it loses the same.
# Unknown types fall back to DEFAULT_LOSS: say "check", never guess that nothing is lost.
LOSSES: dict[str, str] = {
    "azurerm_subscription": "The subscription is cancelled and everything in it stops. Azure keeps it about 90 days.",
    "azurerm_resource_group": "Every resource inside the group, with their data.",
    "azurerm_databricks_workspace": "The Databricks workspace: notebooks, jobs, clusters, its URL and catalog bindings.",
    "azurerm_storage_account": "Every blob, file and table in the account (meeting audio, crawl results), its access "
    "keys and its endpoint name.",
    "azurerm_storage_container": "Every blob in the container.",
    "azurerm_storage_management_policy": "The storage lifecycle rules, until they are recreated.",
    "azurerm_key_vault": "Every secret, key and certificate in the vault.",
    "azurerm_key_vault_secret": "The secret's value and its version history.",
    "azurerm_email_communication_service_domain": "The verified sending domain and its DNS verification values (SPF, "
    "DKIM, DMARC). The DNS records must be added and verified again.",
    "azurerm_email_communication_service": "The email service and every domain and sender under it.",
    "azurerm_email_communication_service_domain_sender_username": "The sender address; mail from it stops.",
    "azurerm_communication_service": "The service's connection string and its link to the email domains.",
    "azurerm_communication_service_email_domain_association": "The link between the email service and its domain; "
    "mail stops until it is restored.",
    "azapi_resource_action": "The action runs again (for example a domain verification).",
    "azuread_application": "The app registration, its client ID and its secrets; anything that signs in with it stops.",
    "azuread_service_principal": "The identity and the access granted to it.",
    "azurerm_role_assignment": "The access this assignment grants, until it is recreated.",
    "azurerm_log_analytics_workspace": "Every log kept in the workspace.",
    "azurerm_container_app_environment": "Every container app in the environment and its default domain.",
    "azurerm_container_app": "The running app, its revisions and its URL.",
    "azurerm_container_registry": "Every image in the registry.",
    "azurerm_consumption_budget_subscription": "The budget alert, until it is recreated.",
    "azurerm_management_group_subscription_association": "The subscription's place under its management group and the "
    "policies it inherits.",
    "azurerm_dns_zone": "Every DNS record in the zone; its name servers change.",
    "azurerm_dns_cname_record": "The DNS value; the name stops resolving until it is recreated.",
    "azurerm_dns_txt_record": "The DNS value, including any domain verification text.",
}
DEFAULT_LOSS = (
    "The resource and anything stored in it. Check what it holds before approving."
)


@dataclass(frozen=True)
class Change:
    """One managed resource the plan touches."""

    address: str
    type: str
    action: str  # create | update | replace | destroy | import | forget
    danger: bool
    loses: str | None
    forced_by: list[str]


@dataclass(frozen=True)
class PlanSummary:
    counts: dict[str, int]
    changes: list[Change]
    commit_sha: str | None
    state_backend: str

    def to_json(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "counts": self.counts,
            "changes": [asdict(c) for c in self.changes],
            "commit_sha": self.commit_sha,
            "state_backend": self.state_backend,
        }


def classify(actions: list[str]) -> str:
    """Terraform's action list → one of create, update, replace, destroy, forget, read, no_op."""
    acts = list(actions or [])
    if "delete" in acts and "create" in acts:
        return "replace"  # ["delete", "create"] or ["create", "delete"] (create_before_destroy)
    if acts == ["create"]:
        return "create"
    if acts == ["update"]:
        return "update"
    if acts == ["delete"]:
        return "destroy"
    if acts == ["forget"]:
        return "forget"  # a `removed` block with destroy = false (Terraform 1.7+)
    if acts == ["read"]:
        return "read"
    if acts in ([], ["no-op"]):
        return "no_op"
    raise ValueError(f"unknown Terraform actions: {acts}")


def _forced_by(change: dict[str, Any]) -> list[str]:
    """The attribute paths that force a replace, e.g. ``location`` or ``tags.env``."""
    out: list[str] = []
    for path in change.get("replace_paths") or []:
        if isinstance(path, list):
            out.append(".".join(str(p) for p in path))
        else:
            out.append(str(path))
    return out


def summarize(
    plan: dict[str, Any],
    *,
    commit_sha: str | None = None,
    state_backend: str = "remote",
) -> PlanSummary:
    """Summarize ``terraform show -json`` output."""
    if state_backend not in ("local", "remote"):
        raise ValueError(
            f"state_backend must be local or remote, not {state_backend!r}"
        )
    counts = {
        "create": 0,
        "update": 0,
        "replace": 0,
        "destroy": 0,
        "import": 0,
        "forget": 0,
        "read": 0,
        "no_op": 0,
    }
    changes: list[Change] = []
    for rc in plan.get("resource_changes") or []:
        change = rc.get("change") or {}
        action = classify(change.get("actions") or [])
        if rc.get("mode") == "data":
            action = "read" if action != "no_op" else "no_op"
        elif action == "no_op" and change.get("importing"):
            action = "import"  # an `import` block with nothing else to change still writes state
        counts[action] += 1
        if action in ("read", "no_op"):
            continue
        danger = action in DANGEROUS
        rtype = rc.get("type") or ""
        address = rc.get("address") or ""
        if rc.get("deposed"):
            address += (
                " (deposed)"  # a leftover object from an earlier create-before-destroy
            )
        changes.append(
            Change(
                address=address,
                type=rtype,
                action=action,
                danger=danger,
                loses=LOSSES.get(rtype, DEFAULT_LOSS) if danger else None,
                forced_by=_forced_by(change) if action == "replace" else [],
            )
        )
    changes.sort(key=lambda c: (ORDER[c.action], c.address))
    return PlanSummary(
        counts=counts,
        changes=changes,
        commit_sha=commit_sha,
        state_backend=state_backend,
    )


def count_line(summary: PlanSummary) -> str:
    """'2 create, 1 update in place, 1 replace, 0 destroy' (then import / forget when there are any)."""
    parts = [f"{summary.counts[k]} {label}" for k, label in COUNT_LABELS.items()]
    parts += [
        f"{summary.counts[k]} {label}"
        for k, label in EXTRA_COUNT_LABELS.items()
        if summary.counts[k]
    ]
    return ", ".join(parts)


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(summary: PlanSummary, *, run_url: str | None = None) -> str:
    lines = [COMMENT_MARKER, f"## Terraform plan: {count_line(summary)}", ""]
    if summary.state_backend == "local":
        lines += [
            (
                "> ⚠️ **The state is local, so this plan isn't the real change.** CI compared the code against an empty "
                "state, so it lists every resource as new. Don't apply from CI until the state moves to the remote "
                "backend (`infra/azure/versions.tf`)."
            ),
            "",
        ]
    dangerous = [c for c in summary.changes if c.danger]
    if not summary.changes:
        lines.append("No changes. Azure already matches the code.")
    else:
        if dangerous:
            lines += [
                f"🔴 **{len(dangerous)} change(s) delete something.** Read these rows before approving.",
                "",
            ]
        else:
            lines += ["Nothing is replaced or destroyed.", ""]
        lines += [
            "| | Action | Address | Type | What it loses |",
            "|---|---|---|---|---|",
        ]
        for c in summary.changes:
            loses = c.loses or ""
            if c.forced_by:
                loses += f" Replaced because {', '.join(f'`{p}`' for p in c.forced_by)} can't change in place."
            lines.append(
                f"| {'🔴' if c.danger else ''} | {ACTION_LABELS[c.action]} | `{_cell(c.address)}` | `{_cell(c.type)}` "
                f"| {_cell(loses.strip()) or '—'} |"
            )
    lines.append("")
    tail = []
    if summary.commit_sha:
        tail.append(f"Commit `{summary.commit_sha[:12]}`.")
    if run_url:
        tail.append(f"Plan run: {run_url}.")
    tail.append(
        'Nothing is applied by this run. Only the owner applies (AGENTS.md, "Cloud infrastructure").'
    )
    lines.append(" ".join(tail))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "plan_json", type=Path, help="output of `terraform show -json tfplan`"
    )
    parser.add_argument(
        "--markdown", type=Path, help="write the plain-words summary here"
    )
    parser.add_argument(
        "--json", dest="json_out", type=Path, help="write summary.json here"
    )
    parser.add_argument(
        "--commit", default=None, help="commit SHA the plan was made from"
    )
    parser.add_argument("--run-url", default=None, help="link to the workflow run")
    parser.add_argument(
        "--state-backend", choices=("local", "remote"), default="remote"
    )
    args = parser.parse_args(argv)

    plan = json.loads(args.plan_json.read_text())
    summary = summarize(plan, commit_sha=args.commit, state_backend=args.state_backend)
    markdown = render_markdown(summary, run_url=args.run_url)
    if args.markdown:
        args.markdown.write_text(markdown)
    if args.json_out:
        args.json_out.write_text(json.dumps(summary.to_json(), indent=2) + "\n")
    if not args.markdown and not args.json_out:
        sys.stdout.write(markdown)
    logger.success("Terraform plan: {}", count_line(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
