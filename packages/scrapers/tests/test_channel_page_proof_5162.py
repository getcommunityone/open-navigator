"""A right-name channel the search gate refused is judged from its own page: the right town in, a namesake out."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Self

import pytest
from scrapers.youtube import channel_page_proof as proof
from scrapers.youtube import load_missing_county_channels as mod
from scrapers.youtube.channel_page_proof import (
    ChannelPage,
    NameIndex,
    PageProver,
    PageRefused,
    PageStore,
    judge,
)

PLACES = [
    ("Salem", "OR", "city", 177_000),
    ("Salem", "OH", "city", 11_000),
    ("Salem", "IN", "city", 6_000),
    ("Philadelphia", "PA", "city", 1_590_000),
    ("Philadelphia", "MS", "city", 7_000),
    ("Irvine", "CA", "city", 310_000),
    ("Irvine", "KY", "city", 2_300),
    ("Franklin", "IN", "city", 25_000),
    ("Franklin", "IN", "town", 9_000),
    ("Franklin", "IN", "town", 5_000),
    ("Franklin County", "IN", "county", 23_000),
    ("Whitley County", "IN", "county", 34_000),
    ("Whitley County", "KY", "county", 36_000),
]
INDEX = NameIndex(PLACES)
UC = "UC" + "a" * 22


def _judge(page: ChannelPage, name: str, state: str, *, title: str, site: str = "", kind: str = "city") -> tuple[bool, str]:
    jtype = "county" if kind == "county" else "municipality"
    return judge(
        page,
        name=name,
        state_code=state,
        website_url=site,
        exact_title=mod.names_only_the_government(title, name, state, jtype),
        only_state=INDEX.only_state(name, state, is_county=kind == "county"),
        shared_in_state=INDEX.shared_in_state(name, state, kind, title),
    )


def test_a_link_naming_the_state_gives_the_channel_to_that_states_town_only() -> None:
    page = ChannelPage(links=["https://facebook.com/CityOfSalemOR"], newest_days=8)
    assert _judge(page, "Salem", "OR", title="CITYOFSALEM") == (True, "page_names_the_state")
    assert _judge(page, "Salem", "IN", title="CITYOFSALEM") == (False, "page_names_another_state")


def test_the_places_own_website_is_proof() -> None:
    page = ChannelPage(links=["https://www.cityofsalemohio.org/council"], newest_days=7)
    assert _judge(page, "Salem", "OH", title="City of Salem", site="http://cityofsalemohio.org")[0]


def test_a_big_city_owns_its_name_and_its_tiny_namesake_does_not() -> None:
    page = ChannelPage(newest_days=6)
    assert _judge(page, "Philadelphia", "PA", title="Philadelphia City Council")[0]
    assert _judge(page, "Irvine", "CA", title="Irvine Council Meetings")[0]
    assert not _judge(page, "Philadelphia", "MS", title="Philadelphia City Council")[0]


def test_a_group_in_the_county_is_not_the_county() -> None:
    page = ChannelPage(description="Serving Whitley County, IN", newest_days=30)
    title = "Community Foundation of Whitley County"
    assert _judge(page, "Whitley County", "IN", title=title, kind="county") == (False, "title_is_not_only_the_government")
    assert _judge(page, "Whitley County", "IN", title="Whitley County Government", kind="county")[0]


@pytest.mark.parametrize(
    ("title", "own"),
    [
        ("Tama County", True),
        ("Tama County Board Meetings", True),
        ("County Of Tama", True),
        ("TamaCounty Official", True),
        ("Tama County Against Turbines", False),
        ("Tama County Social Hour", False),
        ("Tama County's Bell-Times-Courier", False),
        ("TamaCountyWatchman Live News", False),
    ],
)
def test_the_whole_title_is_read_not_only_its_start(title: str, own: bool) -> None:
    assert mod.names_only_the_government(title, "Tama County", "IA", "county") is own


def test_several_governments_of_that_name_in_the_state() -> None:
    page = ChannelPage(description="Franklin, IN", newest_days=1)
    assert _judge(page, "Franklin County", "IN", title="Franklin County Government", kind="county")[0]
    assert _judge(page, "Franklin", "IN", title="City of Franklin")[0]
    assert not _judge(page, "Franklin", "IN", title="Franklin Township", kind="town")[0]
    assert not _judge(page, "Franklin", "IN", title="Franklin County Government")[0]


@pytest.mark.parametrize(
    ("page", "why"),
    [
        (ChannelPage(newest_days=730), "no_upload_in_a_year"),
        (ChannelPage(newest_days=None), "no_upload_in_a_year"),
        (ChannelPage(newest_days=1, country="Canada"), "another_country"),
    ],
)
def test_dead_and_foreign_channels_are_refused(page: ChannelPage, why: str) -> None:
    assert _judge(page, "Philadelphia", "PA", title="Philadelphia City Council") == (False, why)


class _Response:
    def __init__(self, text: str, status_code: int = 200) -> None:
        self.text, self.status_code = text, status_code


class _Session:
    def __init__(self, *responses: _Response) -> None:
        self.responses, self.urls = list(responses), []

    def get(self, url: str, **_kw: Any) -> _Response:
        self.urls.append(url)
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]


@pytest.fixture(autouse=True)
def _no_vpn_check(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(proof, "require_vpn_for_url", lambda _url: None)


def test_only_allowed_pages_are_read_and_a_cut_down_page_is_unread() -> None:
    whole = _Response('{"channelMetadataRenderer":{"description":"x"}} "3 days ago"')
    session = _Session(whole)
    assert proof.read_channel_page("UC1", session).newest_days == 3
    assert [u.rsplit("/", 1)[1] for u in session.urls] == ["about", "videos"]
    old = _Response('{"channelMetadataRenderer":{}} "2 years ago"')
    live = _Response('{"channelMetadataRenderer":{}} "Streamed 5 days ago"')
    streamer = _Session(old, old, live)
    assert proof.read_channel_page("UC1", streamer).newest_days == 5  # meetings are on the Live tab only
    assert streamer.urls[-1].endswith("/streams")
    assert proof.read_channel_page("UC1", _Session(_Response("<html>Before you continue</html>"))) is None
    with pytest.raises(PageRefused):
        proof.read_channel_page("UC1", _Session(_Response("", 429)))


def _check(prover: PageProver, channel_id: str) -> tuple[bool, str, ChannelPage | None]:
    return prover.check(
        channel_id, name="Irvine", state_code="CA", kind="city", website_url="", title="City of Irvine", exact_title=True
    )


def test_a_saved_page_is_not_read_again_and_an_old_one_is(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "pages.jsonl"
    reads: list[str] = []
    monkeypatch.setattr(
        proof, "read_channel_page", lambda cid, _s: reads.append(cid) or ChannelPage(newest_days=1, links=["https://a.gov"])
    )
    assert _check(PageProver(INDEX, PageStore(path), pause_s=0), "UC1")[0]
    assert _check(PageProver(INDEX, PageStore(path), pause_s=0), "UC1")[2] == ChannelPage(newest_days=1, links=["https://a.gov"])
    assert reads == ["UC1"]
    assert PageStore(path, now=9e9).get("UC1") is None


def test_no_page_is_read_after_a_refusal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reads: list[str] = []

    def refuse(cid: str, _session: Any) -> ChannelPage:
        reads.append(cid)
        raise PageRefused("HTTP 429")

    monkeypatch.setattr(proof, "read_channel_page", refuse)
    prover = PageProver(INDEX, PageStore(tmp_path / "p.jsonl"), pause_s=0)
    for cid in ("UC1", "UC2"):
        with pytest.raises(PageRefused):
            _check(prover, cid)
    assert reads == ["UC1"]


def test_one_dropped_connection_does_not_end_the_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def read(cid: str, _session: Any) -> ChannelPage:
        if cid == "UC1":
            raise proof.requests.ConnectionError("closed")
        return ChannelPage(newest_days=1)

    monkeypatch.setattr(proof, "read_channel_page", read)
    prover = PageProver(INDEX, PageStore(tmp_path / "p.jsonl"), pause_s=0)
    assert _check(prover, "UC1")[1] == "page_not_read"
    assert _check(prover, "UC2")[0]


def test_incomplete_pages_in_a_row_stop_the_reads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(proof, "read_channel_page", lambda _cid, _s: None)
    prover = PageProver(INDEX, PageStore(tmp_path / "p.jsonl"), pause_s=0)
    for n in range(proof.MAX_UNREAD_IN_A_ROW - 1):
        assert _check(prover, f"UC{n}")[1] == "page_not_read"
    with pytest.raises(PageRefused):
        _check(prover, "UC9")


@pytest.mark.parametrize("refused", [False, True])
def test_discover_keeps_the_proved_channel_and_requeues_the_place_when_youtube_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, refused: bool
) -> None:
    class FakeDiscovery:
        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *_a: object) -> None:
            return None

        async def discover_channels(self, **_kw: Any) -> list[dict[str, Any]]:
            return [
                {
                    "channel_id": UC, "channel_url": f"https://www.youtube.com/channel/{UC}",
                    "channel_title": "City of Irvine", "discovery_method": "youtube_api",
                }
            ]

    def read(_cid: str, _session: Any) -> ChannelPage:
        if refused:
            raise PageRefused("HTTP 429")
        return ChannelPage(newest_days=1)

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    monkeypatch.setattr(proof, "read_channel_page", read)
    searched: list[str] = []
    row = {
        "jurisdiction_id": "irvine_1", "geoid": "06", "county_name": "Irvine", "entity": "cities",
        "jurisdiction_type": "municipality", "website_url": "", "scraped_youtube_channels": [], "site_checked_at": None,
    }
    out = asyncio.run(
        mod.discover_channels(
            [row], "CA", site_pool_size=0, on_checked=lambda r: searched.append(r["county_name"]),
            page_prover=PageProver(INDEX, PageStore(tmp_path / "p.jsonl"), pause_s=0),
        )
    )
    assert (out[0]["channel_id"], out[0]["discovery_method"]) == (("", "") if refused else (UC, "channel_page_proof"))
    assert searched == ([] if refused else ["Irvine"])
