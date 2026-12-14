"""yt-dlp options for the loader's metadata fallback (#3485). No network."""

from __future__ import annotations

from scrapers.youtube import scrape_youtube_channels as syc


def _scraper(cookies_file=None):
    s = syc.MunicipalYouTubeScraper.__new__(syc.MunicipalYouTubeScraper)
    s.cookies_file = cookies_file
    s.proxy_url = None
    return s


def test_missing_format_does_not_drop_the_video(monkeypatch):
    monkeypatch.setenv("YTDLP_NO_EJS", "1")
    opts = _scraper()._ytdlp_base_opts(max_results=1)
    assert opts["ignore_no_formats_error"] is True
    assert "js_runtimes" not in opts


def test_ejs_solver_on_when_node_is_installed(monkeypatch):
    monkeypatch.delenv("YTDLP_NO_EJS", raising=False)
    monkeypatch.setattr(syc.shutil, "which", lambda name: "/usr/bin/node" if name == "node" else None)
    opts = _scraper()._ytdlp_base_opts(max_results=1)
    assert opts["js_runtimes"] == {"node": {}}
    assert opts["remote_components"] == {"ejs:github"}


def test_no_ejs_without_a_js_runtime(monkeypatch):
    monkeypatch.delenv("YTDLP_NO_EJS", raising=False)
    monkeypatch.setattr(syc.shutil, "which", lambda name: None)
    assert "js_runtimes" not in _scraper()._ytdlp_base_opts(max_results=1)


def test_cookies_file_is_passed(tmp_path, monkeypatch):
    monkeypatch.setenv("YTDLP_NO_EJS", "1")
    cookies = tmp_path / "youtube_cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n")
    opts = _scraper(str(cookies))._ytdlp_base_opts(max_results=1)
    assert opts["cookiefile"] == str(cookies.resolve())
