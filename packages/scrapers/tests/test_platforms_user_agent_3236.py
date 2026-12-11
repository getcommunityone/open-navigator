"""#3236: Legistar's Web API refuses a User-Agent holding a web address; it gets ours without the address."""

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


def test_legistar_api_gets_the_user_agent_without_a_web_address() -> None:
    ua = _seen("https://webapi.legistar.com/v1/sonoma-county/events?$top=1")
    assert ua == phttp.NO_URL_USER_AGENT
    assert "http" not in ua and "github.com" not in ua
    assert ua.startswith(phttp.ROBOT_NAME) and "open-navigator" in ua


def test_every_other_host_keeps_the_full_user_agent() -> None:
    assert _seen("https://sonoma-county.legistar.com/Calendar.aspx") == phttp.USER_AGENT
    assert _seen("https://example.granicus.com/ViewPublisher.php?view_id=1") == phttp.USER_AGENT
    assert phttp.user_agent_for("WEBAPI.legistar.com") == phttp.NO_URL_USER_AGENT
