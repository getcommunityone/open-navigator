"""Reading and downloading the IRS nonprofit list (#3789). The load itself: tests/db/test_irs_bmf_refresh_3789.py."""

from __future__ import annotations

import httpx
import pytest
from ingestion.irs import bmf_refresh as r

HEADER = ",".join(r.COLUMNS)


def make(folder, bodies=None, header=HEADER, skip=()):
    folder.mkdir(parents=True, exist_ok=True)
    for i, region in enumerate(r.REGIONS):
        if region in skip:
            continue
        body = (bodies or {}).get(region, f"00000000{i},  ORG {i} " + "," * (len(r.COLUMNS) - 2))
        (folder / region).write_text(f"{header}\n{body}\n", encoding="latin-1")
    return folder


def test_values_are_trimmed_and_in_column_order(tmp_path):
    got = list(r.read_rows(make(tmp_path / "2026-12-07")))
    assert [x[:2] for x in got] == [[f"00000000{i}", f"ORG {i}"] for i in range(4)]
    assert all(len(x) == len(r.COLUMNS) for x in got)


def test_a_missing_file_column_or_empty_file_stops_it(tmp_path):
    with pytest.raises(r.BadList, match="missing"):
        list(r.read_rows(make(tmp_path / "a", skip={"eo3.csv"})))
    with pytest.raises(r.BadList, match="RULING"):
        list(r.read_rows(make(tmp_path / "b", header=HEADER.replace("RULING", "RULED"))))
    with pytest.raises(r.BadList, match="no organizations"):
        list(r.read_rows(make(tmp_path / "c", bodies={"eo2.csv": ""})))


def test_an_error_page_is_not_a_list(tmp_path):
    with pytest.raises(r.BadList):
        list(r.read_rows(make(tmp_path / "a", bodies={"eo1.csv": "<html>Service unavailable</html>"})))


def test_size_check():
    r.check_size(95, 100)
    with pytest.raises(r.BadList):
        r.check_size(94, 100)
    r.check_size(5, 0)  # first load


def _client(status=200, dates=("Mon, 07 Dec 2026 05:11:52 GMT",) * 4):
    def handler(request):
        i = r.REGIONS.index(request.url.path.rsplit("/", 1)[1])
        return httpx.Response(status if i == 2 else 200, text="x", headers={"last-modified": dates[i]})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_download_names_the_folder_for_the_oldest_file_date(tmp_path):
    dates = ["Mon, 07 Dec 2026 05:11:52 GMT"] * 3 + ["Mon, 09 Nov 2026 05:11:52 GMT"]
    folder = r.download(tmp_path, _client(dates=dates), pause=0)
    assert folder == tmp_path / "2026-11-09"
    assert r.newest_folder(tmp_path) == folder


def test_a_failed_download_leaves_no_folder(tmp_path):
    with pytest.raises(httpx.HTTPStatusError):
        r.download(tmp_path, _client(status=503), pause=0)
    assert list(tmp_path.iterdir()) == []
