"""#1623: the LocalView downloader lists the Dataverse dataset and skips files already present."""
from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from ingestion.localview.download import DownloadSizeError, download, list_files

META = {"data": {"latestVersion": {"files": [
    {"dataFile": {"id": 11, "filename": "meetings.2023.tab", "originalFileName": "meetings.2023.parquet", "originalFileSize": 4}},
    {"dataFile": {"id": 12, "filename": "README.txt", "filesize": 3}},
]}}}


def handler(req: httpx.Request) -> httpx.Response:
    if "/api/datasets/" in req.url.path:
        assert req.headers["user-agent"].startswith("open-navigator")
        return httpx.Response(200, json=META)
    if req.url.path.endswith("/datafile/11"):
        assert req.url.params.get("format") == "original"
        return httpx.Response(200, content=b"PAR1")
    return httpx.Response(404)


def client():
    return httpx.Client(transport=httpx.MockTransport(handler), base_url="https://dataverse.harvard.edu",
                        headers={"User-Agent": "open-navigator (+https://www.communityone.com)"})


def test_list_files_uses_original_names_and_sizes():
    files = list_files(client())
    assert {"id": 11, "name": "meetings.2023.parquet", "size": 4} in files


def test_download_writes_matching_files_and_skips_present(tmp_path: Path):
    files = [f for f in list_files(client()) if f["name"].startswith("meetings.")]
    assert download(client(), files, tmp_path, dry_run=False) == {"downloaded": 1, "skipped": 0}
    assert (tmp_path / "meetings.2023.parquet").read_bytes() == b"PAR1"
    assert download(client(), files, tmp_path, dry_run=False) == {"downloaded": 0, "skipped": 1}


def test_dry_run_writes_nothing(tmp_path: Path):
    files = [{"id": 11, "name": "meetings.2023.parquet", "size": 4}]
    assert download(client(), files, tmp_path, dry_run=True) == {"downloaded": 0, "skipped": 0}
    assert not any(tmp_path.iterdir())


def _body_client(body: bytes, status: int = 200):
    def h(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/datafile/7"):
            return httpx.Response(status, content=body)
        return httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(h), base_url="https://dataverse.harvard.edu")


def test_unknown_size_non_empty_file_is_skipped(tmp_path: Path):
    (tmp_path / "meetings.x.parquet").write_bytes(b"PAR1")
    files = [{"id": 7, "name": "meetings.x.parquet", "size": 0}]
    assert download(_body_client(b"NEW!"), files, tmp_path, dry_run=False) == {"downloaded": 0, "skipped": 1}
    assert (tmp_path / "meetings.x.parquet").read_bytes() == b"PAR1"


def test_existing_zero_byte_file_is_redownloaded(tmp_path: Path):
    (tmp_path / "meetings.x.parquet").write_bytes(b"")
    files = [{"id": 7, "name": "meetings.x.parquet", "size": 4}]
    assert download(_body_client(b"PAR1"), files, tmp_path, dry_run=False) == {"downloaded": 1, "skipped": 0}
    assert (tmp_path / "meetings.x.parquet").read_bytes() == b"PAR1"


def test_existing_wrong_size_file_is_redownloaded(tmp_path: Path):
    (tmp_path / "meetings.x.parquet").write_bytes(b"PA")
    files = [{"id": 7, "name": "meetings.x.parquet", "size": 4}]
    assert download(_body_client(b"PAR1"), files, tmp_path, dry_run=False) == {"downloaded": 1, "skipped": 0}
    assert (tmp_path / "meetings.x.parquet").read_bytes() == b"PAR1"


def test_short_body_raises_and_leaves_no_target_or_part(tmp_path: Path):
    files = [{"id": 7, "name": "meetings.x.parquet", "size": 4}]
    with pytest.raises(DownloadSizeError, match="got 2 bytes, expected 4"):
        download(_body_client(b"PA"), files, tmp_path, dry_run=False)
    assert not (tmp_path / "meetings.x.parquet").exists()
    assert not (tmp_path / "meetings.x.parquet.part").exists()


def test_empty_body_with_unknown_size_is_rejected(tmp_path: Path):
    files = [{"id": 7, "name": "meetings.x.parquet", "size": 0}]
    with pytest.raises(DownloadSizeError):
        download(_body_client(b""), files, tmp_path, dry_run=False)
    assert not any(tmp_path.iterdir())
