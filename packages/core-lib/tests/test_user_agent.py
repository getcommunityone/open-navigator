"""#2701: crawlers identify as open-navigator, never as a browser."""

from core_lib.http import default_user_agent, honest_user_agent

BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"


def test_default_includes_repo_and_contact(monkeypatch):
    monkeypatch.setenv("OPEN_NAVIGATOR_CONTACT_EMAIL", "ops@example.org")
    ua = default_user_agent()
    assert ua.startswith("open-navigator/1.0 (")
    assert "github.com/getcommunityone/open-navigator" in ua
    assert "ops@example.org" in ua


def test_default_without_contact(monkeypatch):
    monkeypatch.delenv("OPEN_NAVIGATOR_CONTACT_EMAIL", raising=False)
    assert default_user_agent() == "open-navigator/1.0 (https://github.com/getcommunityone/open-navigator)"


def test_browser_string_is_ignored(monkeypatch):
    monkeypatch.delenv("OPEN_NAVIGATOR_CONTACT_EMAIL", raising=False)
    monkeypatch.setenv("WIKIDATA_USER_AGENT", BROWSER)
    ua = honest_user_agent("WIKIDATA_USER_AGENT")
    assert "Mozilla" not in ua
    assert ua.startswith("open-navigator/1.0")


def test_open_navigator_string_is_kept(monkeypatch):
    custom = "open-navigator-wikidata/2.0 (https://github.com/getcommunityone/open-navigator)"
    monkeypatch.setenv("WIKIDATA_USER_AGENT", custom)
    assert honest_user_agent("WIKIDATA_USER_AGENT") == custom


def test_unset_env_var_falls_back(monkeypatch):
    monkeypatch.delenv("WIKIDATA_USER_AGENT", raising=False)
    monkeypatch.delenv("OPEN_NAVIGATOR_CONTACT_EMAIL", raising=False)
    assert honest_user_agent("WIKIDATA_USER_AGENT") == default_user_agent()
