"""#3236 / #3237: the meeting reader's User-Agent is the name and the project only; vendor firewalls refuse a web address
(Legistar's API, 403) or a long comment (IQM2, Municode Meetings, no answer)."""

import asyncio

import httpx
from scrapers.platforms import http as phttp


def _seen(url: str) -> str:
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request.headers["user-agent"])
        return httpx.Response(200, json=[])

    async def go() -> None:
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        polite = phttp.PoliteClient(client, min_interval_s=0, use_vpn_bypass=False)
        await polite._raw_get(url)
        await client.aclose()

    asyncio.run(go())
    return sent[0]


def test_user_agent_names_us_with_no_address_or_comment() -> None:
    ua = phttp.USER_AGENT
    assert ua == "OpenNavigatorMeetingReader/1.0 (open-navigator)"
    assert ua.startswith(phttp.ROBOT_NAME + "/")  # the robots.txt product token
    assert "http" not in ua and "github" not in ua and "research" not in ua


def test_every_portal_host_gets_it() -> None:
    for url in (
        "https://webapi.legistar.com/v1/sonoma-county/events?$top=1",
        "https://acworthcityga.iqm2.com/Citizens/Calendar.aspx",
        "https://bristol-in.municodemeetings.com/",
        "https://chico-ca.granicus.com/ViewPublisher.php?view_id=2",
    ):
        assert _seen(url) == phttp.USER_AGENT
