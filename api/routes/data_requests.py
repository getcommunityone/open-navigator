"""Admin list of our data requests to publishers (#2579), API access requests and tech grants (#2869).

Each request is a GitHub issue labelled ``data-request`` in the public repo, with one
``request: *`` status label. The owner sends every request; nothing here sends anything.
Optional table rows (Type, Requested, Granted, Expected reply, Renewal, Value) carry the
kind and dates; a row that is missing or unreadable gives ``None``, never a guess.

    GET /api/data-requests
"""

from __future__ import annotations

import os
import re
import time
from datetime import UTC, datetime
from typing import Any, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.auth import require_admin

router = APIRouter(
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

tracer = trace.get_tracer(__name__)

CACHE_SECONDS = 600
DEFAULT_REPO = "getcommunityone/open-navigator"

Status = Literal[
    "drafted",
    "sent",
    "replied",
    "granted",
    "declined",
    "referred",
    "bounced",
    "no_contact",
    "unknown",
]

# Highest precedence first (#2579 Contract; response categories #2847). "referred" = the
# publisher pointed us to another source; "bounced" = the address failed and nothing else got
# through, so a request that bounced on one address but went through on another stays "sent".
_STATUS_PRECEDENCE: list[tuple[str, Status]] = [
    ("request: granted", "granted"),
    ("request: declined", "declined"),
    ("request: referred", "referred"),
    ("request: replied", "replied"),
    ("request: sent", "sent"),
    ("request: bounced", "bounced"),
    ("request: no contact", "no_contact"),
    ("request: drafted", "drafted"),
]

Kind = Literal["data", "api", "grant"]

_KIND_WORDS: list[tuple[str, Kind]] = [
    ("grant", "grant"),
    ("api", "api"),
    ("data", "data"),
]

_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_ISSUE_REF_RE = re.compile(r"#(\d+)")

_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)\s]+)[^)]*\)")


class DataRequest(BaseModel):
    number: int
    title: str
    url: str
    organization: str | None = None
    source: str | None = None
    source_url: str | None = None
    send_to: str | None = None
    draft_url: str | None = None
    status: Status
    state: Literal["open", "closed"]
    updated_at: str
    kind: Kind = "data"
    requested_on: str | None = None
    granted_on: str | None = None
    expected_on: str | None = None
    renews_on: str | None = None
    value: str | None = None
    related: list[int] = []


class DataRequestsResponse(BaseModel):
    requests: list[DataRequest]
    fetched_at: str


def status_from_labels(labels: list[str]) -> Status:
    """Map ``request: *`` labels to one status; several labels resolve by precedence."""
    have = {label.strip().lower() for label in labels}
    for label, status in _STATUS_PRECEDENCE:
        if label in have:
            return status
    return "unknown"


def parse_request_table(body: str | None) -> dict[str, str]:
    """Rows of the leading two-column markdown table, keyed by the bold row name.

    Only the first table counts: the request's draft follows it in the body, under a heading
    or other text, and its own tables and images must not change a tracker field (#3235).
    The table starts at its first two-cell row; a blank line inside it is skipped, and the
    first line of other text ends it.
    """
    rows: dict[str, str] = {}
    in_table = False
    for line in (body or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if not line.startswith("|"):
            if in_table:
                break
            continue
        cells = [c.strip() for c in line.strip("|").split("|", 1)]
        if len(cells) != 2:
            continue
        in_table = True
        name = cells[0].replace("*", "").strip().lower()
        if name:
            rows[name] = cells[1]
    return rows


def parse_date(cell: str | None) -> str | None:
    """The first real ``YYYY-MM-DD`` date in a cell, as an ISO string; anything else is ``None``."""
    if not cell:
        return None
    m = _DATE_RE.search(cell)
    if not m:
        return None
    try:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).date().isoformat()
    except ValueError:
        return None


def kind_of(type_cell: str | None, title: str) -> Kind:
    """The table's Type row wins; otherwise a ``(tech-grant)`` title is a grant, else a data request."""
    text = (type_cell or "").lower()
    for word, kind in _KIND_WORDS:
        if word in text:
            return kind
    return "grant" if "(tech-grant)" in title.lower() else "data"


def _first_link(cell: str | None) -> tuple[str | None, str | None]:
    if not cell:
        return None, None
    m = _LINK_RE.search(cell)
    if not m:
        return None, None
    return (m.group(1).strip() or None), m.group(2)


def parse_issue(issue: dict[str, Any]) -> DataRequest:
    """One GitHub issue payload -> one row. Missing table rows become ``None``."""
    rows = parse_request_table(issue.get("body"))
    source_name, source_url = _first_link(rows.get("source"))
    if source_name is None and rows.get("source"):
        source_name = rows["source"]
    _, draft_url = _first_link(rows.get("draft (google drive)"))
    labels = [
        (lab.get("name") if isinstance(lab, dict) else str(lab)) or ""
        for lab in issue.get("labels", [])
    ]
    return DataRequest(
        number=issue["number"],
        title=issue.get("title") or "",
        url=issue.get("html_url") or "",
        organization=rows.get("organization") or None,
        source=source_name,
        source_url=source_url,
        send_to=rows.get("send to") or None,
        draft_url=draft_url,
        status=status_from_labels(labels),
        state="closed" if issue.get("state") == "closed" else "open",
        updated_at=issue.get("updated_at") or "",
        kind=kind_of(rows.get("type"), issue.get("title") or ""),
        requested_on=parse_date(rows.get("requested")),
        granted_on=parse_date(rows.get("granted")),
        expected_on=parse_date(rows.get("expected reply")),
        renews_on=parse_date(rows.get("renewal")),
        value=(rows.get("value") or "").strip() or None,
        related=[int(n) for n in _ISSUE_REF_RE.findall(rows.get("related") or "")],
    )


def parse_issues(issues: list[dict[str, Any]]) -> list[DataRequest]:
    """Skip pull requests; newest update first."""
    out = [parse_issue(i) for i in issues if "pull_request" not in i]
    out.sort(key=lambda r: r.updated_at, reverse=True)
    return out


_cache: dict[str, Any] = {"at": 0.0, "value": None}


async def _fetch_issues() -> list[dict[str, Any]]:
    repo = (os.getenv("GITHUB_REPO") or DEFAULT_REPO).strip()
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "open-navigator",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = f"https://api.github.com/repos/{repo}/issues"
    params = {"labels": "data-request", "state": "all", "per_page": 100}
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(url, headers=headers, params=params)
    if resp.status_code != 200:
        logger.error("GitHub issues list failed: {}", resp.status_code)
        raise HTTPException(
            status_code=502,
            detail=f"GitHub returned {resp.status_code} when listing data requests.",
        )
    return resp.json()


@router.get("/data-requests", response_model=DataRequestsResponse)
async def list_data_requests() -> DataRequestsResponse:
    """Data-request issues with their status, cached for 10 minutes."""
    with tracer.start_as_current_span("admin.data_requests") as span:
        now = time.monotonic()
        cached = _cache["value"]
        if cached is not None and now - _cache["at"] < CACHE_SECONDS:
            span.set_attribute("cache_hit", True)
            return cached
        span.set_attribute("cache_hit", False)
        try:
            issues = await _fetch_issues()
        except httpx.HTTPError as exc:
            logger.error("GitHub request error: {}", exc)
            raise HTTPException(
                status_code=502, detail="Could not reach GitHub to list data requests."
            ) from exc
        result = DataRequestsResponse(
            requests=parse_issues(issues),
            fetched_at=datetime.now(UTC).isoformat(),
        )
        span.set_attribute("count", len(result.requests))
        _cache["at"] = now
        _cache["value"] = result
        return result
