"""Offline unit tests for catalog_discovered_channels (#4738)."""

from __future__ import annotations

import json
import urllib.error
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from scrapers.youtube import catalog_discovered_channels as cdc


def test_extract_channel_ref_variants() -> None:
    assert cdc.extract_channel_ref("https://www.youtube.com/@CountyofSacramento1") == ("handle", "CountyofSacramento1")
    assert cdc.extract_channel_ref("https://www.youtube.com/channel/UCnOUhsMipuGIkvtSmV49nvA") == (
        "id",
        "UCnOUhsMipuGIkvtSmV49nvA",
    )
    assert cdc.extract_channel_ref("https://www.youtube.com/user/LACityClerk") == ("user", "LACityClerk")
    assert cdc.extract_channel_ref("UCnOUhsMipuGIkvtSmV49nvA") == ("id", "UCnOUhsMipuGIkvtSmV49nvA")
    assert cdc.extract_channel_ref("") is None


def test_parse_psvs(tmp_path: Path) -> None:
    op = tmp_path / "op.psv"
    op.write_text(
        "status|place|missing_videos|channel_name|channel_url|our_channels_for_place\n"
        "in_catalog|Minneapolis, Minnesota|89|cityofminneapolis|https://www.youtube.com/@cityofminneapolis|1\n"
        "new|Syracuse, New York|400|City of Syracuse|https://www.youtube.com/@CityofSyracuse|0\n",
        encoding="utf-8",
    )
    assert len(cdc.parse_openpublica_psv(op)) == 1
    assert len(cdc.parse_openpublica_psv(op, include_in_catalog=True)) == 2

    lv = tmp_path / "lv.psv"
    lv.write_text(
        "channel_title|channel_id|localview_videos|we_hold_some_videos\n"
        "|UCt6hXG8sD5uzChQQVvnAZhA|1446|t\n",
        encoding="utf-8",
    )
    rows = cdc.parse_localview_psv(lv)
    assert rows == [
        {
            "channel_title": "",
            "channel_id": "UCt6hXG8sD5uzChQQVvnAZhA",
            "localview_videos": "1446",
            "we_hold_some_videos": "t",
        }
    ]


def test_split_place_label_and_normalize() -> None:
    assert cdc.split_place_label("Sacramento County, California") == ("Sacramento", "CA", True)
    assert cdc.split_place_label("St Albans, West Virginia") == ("St Albans", "WV", False)
    assert cdc.split_place_label("Butte-Silver Bow, Montana") == ("Butte-Silver Bow", "MT", False)
    assert cdc.normalize_place_name("St Albans") == cdc.normalize_place_name("St. Albans")
    assert cdc.normalize_place_name("Anchorage municipality") == cdc.normalize_place_name("Anchorage")
    assert cdc.normalize_place_name("Butte-Silver Bow (balance)") == cdc.normalize_place_name("Butte-Silver Bow")


def test_classify_non_government_catches_3_lv_junk_and_keeps_gov() -> None:
    # 3 non-government LocalView channels from #4738
    sun = cdc.ChannelMeta(
        channel_id="UCoAftBS5GN4TXyLauAK95dA",
        title="Mount Vernon-Lisbon Sun",
        description="",
        video_count=488,
    )
    assert cdc.classify_non_government(sun)[:2] == (False, True)
    assert "local_newspaper" in (cdc.classify_non_government(sun)[2] or "")

    kdew = cdc.ChannelMeta(
        channel_id="UCA2HoHrIQaYh-Qfiyt14bgA",
        title="KDEW268",
        description="",
        video_count=0,
    )
    assert cdc.classify_non_government(kdew)[:2] == (False, True)
    assert "empty_non_government_channel" in (cdc.classify_non_government(kdew)[2] or "")

    radio = cdc.ChannelMeta(
        channel_id="UC35Csc9ZhLHv0VC7hRuOrYw",
        title="Next Door Radio",
        description="Next Door Radio is your online next door neighbor. Tune into listen to 70's, 80's, Classic Rock, and Beach Music.",
        video_count=823,
    )
    assert cdc.classify_non_government(radio)[:2] == (False, True)
    assert "music_radio_station" in (cdc.classify_non_government(radio)[2] or "")

    # Government and community media PEG channels must pass
    bctv = cdc.ChannelMeta(
        channel_id="UCMUtqU7MJVqCwbWNfBdSrxQ",
        title="Brattleboro Community TV",
        description="BCTV is your community media center serving southern Windham County, VT.",
        video_count=10341,
    )
    assert cdc.classify_non_government(bctv) == (True, False, None)

    clinton = cdc.ChannelMeta(
        channel_id="UCPMnUQW7MKZYyYl5sSP9BYQ",
        title="Clintonnc1",
        description="Keeping Clinton citizens and visitors up to date with happenings in Clinton, NC.",
        video_count=189,
    )
    assert cdc.classify_non_government(clinton) == (True, False, None)


def test_pick_jurisdiction_edge_cases() -> None:
    rows = [
        cdc.JurisdictionRow("st_albans_5471212", "5471212", "WV", "West Virginia", "St. Albans", "city", True, 10753),
        cdc.JurisdictionRow("ypsilanti_2689140", "2689140", "MI", "Michigan", "Ypsilanti", "city", True, 20204),
        cdc.JurisdictionRow("ypsilanti_charter_2616189160", "2616189160", "MI", "Michigan", "Ypsilanti charter", "town", True, None),
        cdc.JurisdictionRow("monterey_0648872", "0648872", "CA", "California", "Monterey", "city", True, 30007),
        cdc.JurisdictionRow("monterey_06053", "06053", "CA", "California", "Monterey County", "county", True, 439035),
        cdc.JurisdictionRow("anchorage_02020", "02020", "AK", "Alaska", "Anchorage Municipality", "county", True, 290674),
        cdc.JurisdictionRow("anchorage_0203000", "0203000", "AK", "Alaska", "Anchorage municipality", "city", True, 290674),
        cdc.JurisdictionRow("bloomington_1805860", "1805860", "IN", "Indiana", "Bloomington", "city", True, 79006),
        cdc.JurisdictionRow("bloomington_1810505878", "1810505878", "IN", "Indiana", "Bloomington", "town", True, None),
        cdc.JurisdictionRow("monterey_unified", "0699999", "CA", "California", "Monterey", "school_district", True, 50000),
    ]
    aliases = {("AK", "anchorage"): "anchorage_0203000"}

    # St Albans (no period) -> St. Albans
    assert cdc.pick_jurisdiction(rows, target_name="St Albans", target_state="WV").jurisdiction_id == "st_albans_5471212"
    # Ypsilanti Township via exact GEOID
    assert (
        cdc.pick_jurisdiction(
            rows,
            target_name="Ypsilanti Township",
            target_state="MI",
            geoid="2616189160",
        ).jurisdiction_id
        == "ypsilanti_charter_2616189160"
    )
    # Ypsilanti Township via charter-name fallback
    assert (
        cdc.pick_jurisdiction(rows, target_name="Ypsilanti Township", target_state="MI").jurisdiction_id
        == "ypsilanti_charter_2616189160"
    )
    # City preferred over county & school_district
    assert cdc.pick_jurisdiction(rows, target_name="Monterey", target_state="CA").jurisdiction_id == "monterey_0648872"
    assert (
        cdc.pick_jurisdiction(rows, target_name="Monterey", target_state="CA", is_county=True).jurisdiction_id
        == "monterey_06053"
    )
    # Alias wins for consolidated city-borough
    assert (
        cdc.pick_jurisdiction(rows, target_name="Anchorage", target_state="AK", aliases=aliases).jurisdiction_id
        == "anchorage_0203000"
    )
    # City preferred over town
    assert cdc.pick_jurisdiction(rows, target_name="Bloomington", target_state="IN").jurisdiction_id == "bloomington_1805860"


def test_resolve_localview_target_from_title_catches_mistags() -> None:
    assert cdc.resolve_localview_target_from_title("City of Santa Clara", "Santa Clarita", "0669088") == (
        "Santa Clara",
        None,
        True,
    )
    assert cdc.resolve_localview_target_from_title("Ypsilanti Township", "Ypsilanti", "2689140") == (
        "Ypsilanti Township",
        None,
        True,
    )
    # Matching title (including trailing state/suffix words) leaves LocalView geoid intact
    assert cdc.resolve_localview_target_from_title("Town of Matthews", "Matthews", "3741960") == (
        "Matthews",
        "3741960",
        False,
    )
    assert cdc.resolve_localview_target_from_title("City of Monroe NC Government", "Monroe", "3743920") == (
        "Monroe",
        "3743920",
        False,
    )
    assert cdc.resolve_localview_target_from_title("City of Wilmington GovStream", "Wilmington", "3774440") == (
        "Wilmington",
        "3774440",
        False,
    )


def test_upsert_actions_preserves_existing_rows() -> None:
    cur = MagicMock()
    # First insert succeeds (rowcount=1), second skips existing (rowcount=0)
    cur.rowcount = 1
    gov = cdc.CatalogAction(
        source="openpublica_psv",
        discovery_method=cdc.DISCOVERY_OPENPUBLICA,
        channel_id="UCnOUhsMipuGIkvtSmV49nvA",
        channel_url="https://www.youtube.com/channel/UCnOUhsMipuGIkvtSmV49nvA",
        channel_title="County of Sacramento",
        status="add_gov",
        is_government=True,
        flagged_as_junk=False,
        in_localview=False,
        channel_type="county",
        jurisdiction={"jurisdiction_id": "sacramento_06067", "state_code": "CA"},
    )
    junk = cdc.CatalogAction(
        source="localview_psv",
        discovery_method=cdc.DISCOVERY_LOCALVIEW,
        channel_id="UC35Csc9ZhLHv0VC7hRuOrYw",
        channel_url="https://www.youtube.com/channel/UC35Csc9ZhLHv0VC7hRuOrYw",
        channel_title="Next Door Radio",
        status="flag_junk",
        is_government=False,
        flagged_as_junk=True,
        flag_reason="music_radio_station",
        in_localview=True,
    )
    counts = cdc.upsert_actions(cur, [gov, junk])
    assert counts["catalog_inserted"] == 2
    assert counts["classification_inserted"] == 1
    for call in cur.execute.call_args_list:
        sql = call.args[0]
        assert "ON CONFLICT (channel_id) DO NOTHING" in sql


def test_yt_get_json_stops_on_non_quota_403() -> None:
    pool = MagicMock()
    pool.current.return_value = "fake-key"
    pool.label.return_value = "YOUTUBE_API_KEY"
    err_body = json.dumps({"error": {"code": 403, "errors": [{"reason": "forbidden"}], "message": "blocked"}}).encode()
    http_err = urllib.error.HTTPError("https://example.com", 403, "Forbidden", {}, BytesIO(err_body))
    with (
        patch("urllib.request.urlopen", side_effect=http_err),
        pytest.raises(cdc.YouTubeStopError, match="403"),
    ):
        cdc._yt_get_json("https://www.googleapis.com/youtube/v3/channels?part=snippet", key_pool=pool)
    pool.mark_exhausted.assert_not_called()
