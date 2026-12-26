"""Offline tests for XML safety, S3 pagination guards, and temp-file cleanup."""
from __future__ import annotations

from pathlib import Path
import sys

import httpx
import pytest

_ACCESSIBILITY_SRC = str(Path(__file__).resolve().parents[1] / "packages" / "accessibility" / "src")
if _ACCESSIBILITY_SRC not in sys.path:
    sys.path.insert(0, _ACCESSIBILITY_SRC)

from accessibility import verapdf_cli  # noqa: E402
from ingestion.givingtuesday import download  # noqa: E402


def _s3_xml(keys: list[tuple[str, int]], *, truncated: bool = False, next_token: str | None = None) -> bytes:
    contents = "".join(
        f"<Contents><Key>{key}</Key><Size>{size}</Size></Contents>"
        for key, size in keys
    )
    trunc = f"<IsTruncated>{'true' if truncated else 'false'}</IsTruncated>"
    tok = f"<NextContinuationToken>{next_token}</NextContinuationToken>" if next_token else ""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
        f"{contents}{trunc}{tok}</ListBucketResult>"
    ).encode("utf-8")


def test_parse_s3_list_xml_guards():
    with pytest.raises(ValueError, match="Empty"):
        download._parse_s3_list_xml(b"")

    with pytest.raises(ValueError, match="DTD"):
        download._parse_s3_list_xml(
            b'<!DOCTYPE x [<!ENTITY lol "lol">]><ListBucketResult/>'
        )

    valid = _s3_xml([("EfileDataMarts/2025_08_29_Missions.csv", 123)])
    root = download._parse_s3_list_xml(valid)
    assert root.tag.endswith("ListBucketResult")


def test_parse_s3_list_xml_rejects_oversized(monkeypatch):
    monkeypatch.setattr(download, "_MAX_LIST_XML_BYTES", 32)
    with pytest.raises(ValueError, match="exceeds max"):
        download._parse_s3_list_xml(_s3_xml([("EfileDataMarts/2025_08_29_Missions.csv", 1)]))


@pytest.mark.asyncio
async def test_list_datamarts_paginates_and_dedupes():
    def _handler(req: httpx.Request) -> httpx.Response:
        if req.url.params.get("continuation-token") == "page2":
            return httpx.Response(
                200,
                content=_s3_xml([("EfileDataMarts/2025_09_01_Missions.csv", 200)]),
            )
        return httpx.Response(
            200,
            content=_s3_xml(
                [("EfileDataMarts/2025_08_01_Missions.csv", 100)],
                truncated=True,
                next_token="page2",
            ),
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        datamarts = await download.list_datamarts(client)

    assert len(datamarts) == 1
    assert datamarts[0].date == "2025_09_01"
    assert datamarts[0].size == 200


@pytest.mark.asyncio
async def test_list_datamarts_rejects_repeated_token():
    def _handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=_s3_xml(
                [("EfileDataMarts/2025_08_01_Missions.csv", 100)],
                truncated=True,
                next_token="stuck",
            ),
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        with pytest.raises(RuntimeError, match="repeated continuation token"):
            await download.list_datamarts(client)


@pytest.mark.asyncio
async def test_list_datamarts_rejects_excessive_pages(monkeypatch):
    monkeypatch.setattr(download, "_MAX_LIST_PAGES", 2)
    counter = {"n": 0}

    def _handler(_req: httpx.Request) -> httpx.Response:
        counter["n"] += 1
        return httpx.Response(
            200,
            content=_s3_xml(
                [(f"EfileDataMarts/2025_08_0{counter['n']}_M.csv", 1)],
                truncated=True,
                next_token=f"tok-{counter['n']}",
            ),
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        with pytest.raises(RuntimeError, match="exceeded 2 pages"):
            await download.list_datamarts(client)


@pytest.mark.asyncio
async def test_stream_to_file_cleans_up_part_on_error(tmp_path: Path):
    dest = tmp_path / "data.csv"
    part = dest.with_suffix(".csv.part")

    class _FailingStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"partial-data"
            raise httpx.ReadError("network dropped")

    def _handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, stream=_FailingStream())

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        with pytest.raises(httpx.ReadError, match="network dropped"):
            await download._stream_to_file(client, "https://example.com/data.csv", dest)

    assert not dest.exists()
    assert not part.exists()


@pytest.mark.asyncio
async def test_stream_to_file_replaces_dest_on_success(tmp_path: Path):
    dest = tmp_path / "ok.csv"
    part = dest.with_suffix(".csv.part")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, content=b"a,b\n1,2\n"))
    ) as client:
        written = await download._stream_to_file(client, "https://example.com/ok.csv", dest)

    assert written == 8
    assert dest.read_bytes() == b"a,b\n1,2\n"
    assert not part.exists()


def test_verapdf_parse_valid_xml_report():
    xml = """<report><jobs><job>
      <validationReport isCompliant="true" profileName="PDF/UA-1" statement="Compliant">
        <details passedRules="10" failedRules="0" passedChecks="50" failedChecks="0"/>
      </validationReport>
    </job></jobs></report>"""
    parsed = verapdf_cli.parse_verapdf_output(xml)
    assert parsed["isCompliant"] is True
    assert parsed["profileName"] == "PDF/UA-1"
    assert parsed["details"]["passedRules"] == 10


def test_verapdf_blocks_dtd_and_oversized_xml(monkeypatch):
    dtd = '<!DOCTYPE report [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><report>&xxe;</report>'
    with pytest.raises(ValueError, match="DTD"):
        verapdf_cli._parse_xml_report(dtd)
    assert verapdf_cli.parse_verapdf_output(dtd) == {}

    monkeypatch.setattr(verapdf_cli, "_MAX_XML_REPORT_BYTES", 16)
    xml = "<report><jobs><job/></jobs></report>"
    with pytest.raises(ValueError, match="exceeds max"):
        verapdf_cli._parse_xml_report(xml)
    assert verapdf_cli.parse_verapdf_output(xml) == {}
