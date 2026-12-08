"""LocalView v27 loader (#2500): pure helpers."""

from __future__ import annotations

import gzip
import io
import tarfile

from ingestion.localview import dataverse as lv

ROW = {
    "id": "q60HRvY9-2k",
    "title": "Streaming LIVE: Aurora City Council Meeting | 01-13-2026",
    "description": "Streaming LIVE: Aurora City Council Meeting",
    "published_at": "2026-01-14 13:52:03+00:00",
    "view_count": "363",
    "like_count": "4",
    "comment_count": "0",
    "duration": "PT1H37M2S",
    "channel_id": "UCEOcAx1mv3NSs1HLuqXWxqA",
    "st_fips": "1703012",
    "place_names": "Aurora city",
    "multiple_cities": 0,
    "predicted_st_fips": "",
    "meeting_date": "2026-01-13 00:00:00",
    "government_type": "MUNICIPAL COUNCIL",
}


def test_meta_row_maps_place_state_date_and_counts():
    r = lv.meta_row(ROW)
    assert r is not None
    assert r["datasource_id"] == "q60HRvY9-2k"
    assert r["datasource"] == "localview"
    assert r["state_code"] == "IL" and r["state"] == "Illinois"
    assert r["jurisdiction_name"] == "Aurora" and r["st_fips"] == "1703012"
    assert r["jurisdiction_type"] == "city"
    assert r["event_date"].date().isoformat() == "2026-01-13"
    assert r["vid_views"] == 363 and r["vid_comments"] == 0
    assert r["vid_length_min"] == 97.03
    assert r["video_url"] == "https://www.youtube.com/watch?v=q60HRvY9-2k"
    assert r["channel_id"] == "UCEOcAx1mv3NSs1HLuqXWxqA"


def test_meta_row_without_id_or_place_degrades_honestly():
    assert lv.meta_row({**ROW, "id": "  "}) is None
    r = lv.meta_row({**ROW, "st_fips": "", "predicted_st_fips": "", "place_names": "", "government_type": "UNKNOWN"})
    assert r["state_code"] is None and r["jurisdiction_name"] is None and r["jurisdiction_type"] == "unknown"


def test_duration_minutes():
    assert lv.duration_minutes("PT35M12S") == 35.2
    assert lv.duration_minutes("P1DT2H") == 1560.0
    assert lv.duration_minutes("") is None and lv.duration_minutes("garbage") is None


def test_transcript_name_and_usable_text():
    assert lv.transcript_name("transcripts/UCabc__q60HRvY9-2k.txt") == ("UCabc", "q60HRvY9-2k")
    assert lv.transcript_name("UCabc__a__b.txt") == ("UCabc", "a__b")
    assert lv.transcript_name("UC-0kx__02f0C7hA6wg.txt.gz") == ("UC-0kx", "02f0C7hA6wg")
    assert lv.transcript_name("readme.md") is None
    assert lv.usable_transcript("<No transcript available>") is None
    assert lv.usable_transcript("too short") is None
    long = "the council will now come to order " * 5
    assert lv.usable_transcript("  " + long) == long.strip()


def test_stream_reader_feeds_tarfile_streaming_mode():
    body = ("call to order " * 20).encode()
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        info = tarfile.TarInfo("UCx__vid1.txt")
        info.size = len(body)
        tar.addfile(info, io.BytesIO(body))
    data = raw.getvalue()
    chunks = iter([data[i : i + 700] for i in range(0, len(data), 700)])
    with tarfile.open(fileobj=lv._StreamReader(chunks), mode="r|") as tar:
        got = [(m.name, tar.extractfile(m).read()) for m in tar]
    assert got == [("UCx__vid1.txt", body)]


def test_member_text_unzips_gz_members():
    assert lv.member_text("UCx__v.txt.gz", gzip.compress(b"hello council")) == "hello council"
    assert lv.member_text("UCx__v.txt", b"plain") == "plain"


def test_pick_place_uses_localviews_best_guess_for_multi_place_meetings():
    assert lv.pick_place("41059; 4175650", "41059", "Umatilla County; Umatilla city") == ("41059", "Umatilla County")
    assert lv.pick_place("41059; 4175650", "4175650", "Umatilla County; Umatilla city") == ("4175650", "Umatilla city")
    assert lv.pick_place("41059; 4175650", "", "Umatilla County; Umatilla city") == ("41059", "Umatilla County")
    assert lv.pick_place("1703012", "", "Aurora city") == ("1703012", "Aurora city")
    assert lv.pick_place("", "", "") == (None, None)
    r = lv.meta_row({**ROW, "st_fips": "41059; 4175650", "predicted_st_fips": "4175650",
                     "place_names": "Umatilla County; Umatilla city", "multiple_cities": 1})
    assert r["st_fips"] == "4175650" and r["state_code"] == "OR" and r["jurisdiction_name"] == "Umatilla"


class _FlakyResponse:
    def __init__(self, chunks, status=200):
        self.chunks, self.status_code = chunks, status

    def raise_for_status(self):
        pass

    def iter_bytes(self, _n):
        for c in self.chunks:
            if c is None:
                raise lv.httpx.RemoteProtocolError("peer closed connection")
            yield c


class _FlakyClient:
    """First request drops after two chunks; the Range request returns the rest."""

    def __init__(self, data):
        self.data, self.ranges = data, []

    def stream(self, _method, _url, headers=None):
        import contextlib

        rng = (headers or {}).get("Range")
        self.ranges.append(rng)
        if rng is None:
            resp = _FlakyResponse([self.data[:300], self.data[300:600], None])
        else:
            start = int(rng.split("=")[1].rstrip("-"))
            resp = _FlakyResponse([self.data[start:]], status=206)
        return contextlib.nullcontext(resp)


def test_resumable_download_reconnects_with_range_and_tar_reads_through():
    body = ("public comment period " * 40).encode()
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        info = tarfile.TarInfo("UCx__vid9.txt.gz")
        gz = gzip.compress(body)
        info.size = len(gz)
        tar.addfile(info, io.BytesIO(gz))
    client = _FlakyClient(raw.getvalue())
    src = lv._ResumableDownload(client, "https://example.test/f", sleep=lambda _s: None)
    with tarfile.open(fileobj=src, mode="r|") as tar:
        got = [lv.member_text(m.name, tar.extractfile(m).read()) for m in tar]
    assert got == [body.decode()]
    assert client.ranges == [None, "bytes=600-"] and src.retries == 1
