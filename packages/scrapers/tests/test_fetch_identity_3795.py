"""YouTube and archive audio fetchers must identify themselves (#3795)."""

from pathlib import Path


def test_fetchers_do_not_impersonate_browsers():
    packages = Path(__file__).resolve().parents[2]
    roots = (packages / "scrapers/src/scrapers/youtube", packages / "llm/src/llm/gpu")
    offenders = []
    for root in roots:
        assert root.is_dir(), root
        for path in sorted(root.rglob("*.py")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if "Mozilla/" in line and "open-navigator" not in line:
                    offenders.append(f"{path.relative_to(packages)}:{number}")
    assert not offenders, offenders


def test_yt_dlp_metadata_and_archive_audio_headers():
    from core_lib.http import USER_AGENT
    from llm.gpu.diarize_common import FETCH_HEADERS
    from scrapers.youtube.backfill_bronze_youtube_publish_dates import _build_ytdlp_opts

    opts = _build_ytdlp_opts(cookiefile=None, cookiesfrombrowser=None, proxy=None, include_ejs=False)
    assert opts["http_headers"]["User-Agent"] == USER_AGENT
    assert FETCH_HEADERS["User-Agent"] == USER_AGENT
