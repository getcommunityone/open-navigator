"""The reader takes a recording a person saved by hand (#3465): a local path, no fetch."""

from pathlib import Path

import pytest
from llm.gemini import openpublica_audio as oa


def test_web_links_are_not_local():
    assert oa.local_media_path("https://archive.org/download/x/y.mp3") is None


def test_saved_mp3_is_used_without_a_fetch(tmp_path: Path):
    src = tmp_path / "saved.mp3"
    src.write_bytes(b"audio")
    out = oa.download_audio(str(src), tmp_path / "work")
    assert out.read_bytes() == b"audio"
    out2 = oa.download_audio(f"file://{src}", tmp_path / "work2")
    assert out2.read_bytes() == b"audio"


def test_missing_saved_file_raises(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        oa.local_media_path(str(tmp_path / "gone.mp3"))
