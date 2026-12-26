"""Offline tests for scrapers.irs.enrich_nonprofits_gt990 hardening."""
from __future__ import annotations

import ast
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

from scrapers.irs import enrich_nonprofits_gt990 as mod


_VALID_990_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<Return>
  <ReturnData>
    <IRS990>
      <TotalRevenueAmt>125000</TotalRevenueAmt>
      <TotalExpensesAmt>100000</TotalExpensesAmt>
      <WebsiteAddressTxt>https://example.org</WebsiteAddressTxt>
      <ActivityOrMissionDesc>Community health education</ActivityOrMissionDesc>
    </IRS990>
  </ReturnData>
</Return>
"""


def _make_enricher(tmp_path: Path, s3_client=None) -> mod.GivingTuesday990Enricher:
    enricher = object.__new__(mod.GivingTuesday990Enricher)
    enricher.cache_dir = tmp_path / "cache"
    enricher.cache_dir.mkdir(parents=True, exist_ok=True)
    enricher.use_local_xmls = False
    enricher.bucket = "gt990datalake-rawdata"
    enricher.s3 = s3_client
    enricher.max_concurrent = 4
    enricher.semaphore = asyncio.Semaphore(4)
    enricher.index_df = pd.DataFrame()
    enricher.find_filing = lambda _ein: None
    return enricher


class _FakeBody:
    def __init__(self, data: bytes, *, raise_on_read: Exception | None = None) -> None:
        self._data = data
        self._raise = raise_on_read
        self.read_limit: int | None = None
        self.closed = False

    def read(self, amt: int | None = None) -> bytes:
        self.read_limit = amt
        if self._raise is not None:
            raise self._raise
        return self._data if amt is None else self._data[:amt]

    def close(self) -> None:
        self.closed = True


class _FakeNoSuchKey(Exception):
    pass


class _FakeS3Exceptions:
    NoSuchKey = _FakeNoSuchKey


class _FakeS3:
    def __init__(self, body: _FakeBody | None = None, *, raise_exc: Exception | None = None) -> None:
        self._body = body
        self._raise_exc = raise_exc
        self.exceptions = _FakeS3Exceptions()
        self.calls: list[tuple[str, str]] = []

    def get_object(self, *, Bucket: str, Key: str):
        self.calls.append((Bucket, Key))
        if self._raise_exc is not None:
            raise self._raise_exc
        return {"Body": self._body}


def test_validate_xml_payload_rejects_empty_oversized_and_dtd():
    with pytest.raises(ValueError, match="Empty"):
        mod._validate_xml_payload(b"")

    with pytest.raises(ValueError, match="exceeds max"):
        mod._validate_xml_payload(b"<Return/>", max_bytes=4)

    dtd = b'<?xml version="1.0"?><!DOCTYPE Return [<!ENTITY lol "lol">]><Return/>'
    with pytest.raises(ValueError, match="DTD"):
        mod._validate_xml_payload(dtd)

    padded_dtd = b" " * 5000 + b"<!doctype Return><Return/>"
    with pytest.raises(ValueError, match="DTD"):
        mod._validate_xml_payload(padded_dtd)

    assert mod._validate_xml_payload("<Return/>") == b"<Return/>"


def test_parse_990_xml_valid_and_utc_timestamp(tmp_path: Path):
    pytest.importorskip("xmltodict")
    enricher = _make_enricher(tmp_path)
    result = enricher.parse_990_xml(_VALID_990_XML, {"TaxPeriod": "2024", "FormType": "990"})
    assert result["form_990_status"] == "found"
    assert result["form_990_total_revenue"] == 125000.0
    assert result["form_990_total_expenses"] == 100000.0
    assert result["form_990_net_income"] == 25000.0
    assert result["form_990_website"] == "https://example.org"
    ts = datetime.fromisoformat(result["form_990_last_updated"])
    assert ts.tzinfo is timezone.utc


def test_parse_990_xml_blocks_dtd_and_oversized(tmp_path: Path, monkeypatch):
    pytest.importorskip("xmltodict")
    enricher = _make_enricher(tmp_path)
    dtd = b'<!DOCTYPE Return [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><Return>&xxe;</Return>'
    res_dtd = enricher.parse_990_xml(dtd, {})
    assert res_dtd["form_990_status"] == "parse_error"
    assert datetime.fromisoformat(res_dtd["form_990_last_updated"]).tzinfo is timezone.utc

    monkeypatch.setattr(mod, "_MAX_XML_BYTES", 10)
    res_big = enricher.parse_990_xml(_VALID_990_XML, {})
    assert res_big["form_990_status"] == "parse_error"


def test_parse_990_xml_non_numeric_field_becomes_none(tmp_path: Path):
    pytest.importorskip("xmltodict")
    xml = b"""<Return><ReturnData><IRS990>
      <TotalRevenueAmt>not-a-number</TotalRevenueAmt>
    </IRS990></ReturnData></Return>"""
    enricher = _make_enricher(tmp_path)
    res = enricher.parse_990_xml(xml, {})
    assert res["form_990_status"] == "found"
    assert res["form_990_total_revenue"] is None


@pytest.mark.asyncio
async def test_fetch_and_parse_990_reads_s3_bounded_and_closes_body(tmp_path: Path):
    body = _FakeBody(_VALID_990_XML)
    s3 = _FakeS3(body=body)
    enricher = _make_enricher(tmp_path, s3_client=s3)
    enricher.parse_990_xml = lambda xml, _info: {
        "form_990_status": "found" if xml == _VALID_990_XML else "parse_error",
        "form_990_last_updated": mod._utc_now_iso(),
    }

    # Seed corrupt cache file to verify narrow JSONDecodeError recovery
    (enricher.cache_dir / "123456789.json").write_text("{corrupt", encoding="utf-8")

    result = await enricher.fetch_and_parse_990("123456789", {"ObjectId": "202401"})
    assert result["form_990_status"] == "found"
    assert body.closed is True
    assert body.read_limit == mod._MAX_XML_BYTES + 1
    assert s3.calls == [("gt990datalake-rawdata", "EfileData/XmlFiles/202401_public.xml")]


def test_read_s3_xml_closes_body_on_read_error(tmp_path: Path):
    body = _FakeBody(b"", raise_on_read=RuntimeError("stream reset"))
    s3 = _FakeS3(body=body)
    enricher = _make_enricher(tmp_path, s3_client=s3)

    with pytest.raises(RuntimeError, match="stream reset"):
        enricher._read_s3_xml("EfileData/XmlFiles/bad_public.xml")
    assert body.closed is True


@pytest.mark.asyncio
async def test_enrich_dataframe_skip_enriched_handles_naive_and_utc_timestamps(tmp_path: Path):
    enricher = _make_enricher(tmp_path)
    recent_utc = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    recent_naive = (datetime.now(timezone.utc) - timedelta(days=2)).replace(tzinfo=None).isoformat()
    stale_utc = (datetime.now(timezone.utc) - timedelta(days=500)).isoformat()

    df = pd.DataFrame(
        [
            {"ein": "111111111", "form_990_last_updated": recent_utc, "form_990_status": "found"},
            {"ein": "222222222", "form_990_last_updated": recent_naive, "form_990_status": "found"},
            {"ein": "333333333", "form_990_last_updated": stale_utc, "form_990_status": "found"},
        ]
    )

    out = await enricher.enrich_dataframe(df, skip_enriched=True, max_age_days=30)
    by_ein = {row["ein"]: row for row in out.to_dict("records")}
    assert by_ein["111111111"]["form_990_status"] == "found"
    assert by_ein["222222222"]["form_990_status"] == "found"
    assert by_ein["333333333"]["form_990_status"] == "not_found"


def test_source_has_no_get_event_loop_or_bare_except():
    root = Path(__file__).resolve().parents[1]
    src = (root / "packages/scrapers/src/scrapers/irs/enrich_nonprofits_gt990.py").read_text(
        encoding="utf-8"
    )
    assert "get_event_loop" not in src
    tree = ast.parse(src)
    bare_handlers = [n for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler) and n.type is None]
    assert bare_handlers == []
