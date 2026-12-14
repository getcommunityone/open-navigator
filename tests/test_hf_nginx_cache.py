"""The Space's nginx must never cache the service worker files (#913, #918).

The app is a PWA. A device keeps serving the old site from its cache until it sees a new
`sw.js`; when that file was sent with a day-long cache, a phone still showed the old Chat page
an hour after a deploy.

#918: the first fix put the rule at server level, where it never applied to the `.js` files.
nginx tries the nested regex rules of the matched prefix location first, in order, and
`location /` has a nested rule for every `.js`. So the rule has to be nested in `location /`
and come before that one. These tests pin the placement, not just the text.
"""

from __future__ import annotations

import re
from pathlib import Path

CONF = (Path(__file__).resolve().parents[1] / ".huggingface" / "nginx.conf").read_text()
SW_RULE = re.compile(r"location ~ (\S*sw\\\.js\S*) \{")
STATIC_RULE = "location ~* \\.(js|css|"


def _block(text: str, start: int) -> str:
    """The text of the brace block that opens at or after ``start``."""
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        depth += text[j] == "{"
        depth -= text[j] == "}"
        if depth == 0:
            return text[i : j + 1]
    raise AssertionError("unbalanced braces in nginx.conf")


def _root_location() -> str:
    m = re.search(r"\n        location / \{", CONF)
    assert m, "no `location /` block in .huggingface/nginx.conf"
    return _block(CONF, m.start())


def test_service_worker_files_are_sent_no_cache():
    m = SW_RULE.search(CONF)
    assert m, "no location block for the service worker files"
    block = _block(CONF, m.start())
    assert 'add_header Cache-Control "no-cache, no-store, must-revalidate";' in block
    assert "max-age" not in block and "expires" not in block


def test_the_rule_covers_every_file_the_pwa_plugin_emits():
    regex = re.compile(SW_RULE.search(CONF).group(1))
    for path in (
        "/sw.js",
        "/registerSW.js",
        "/workbox-9c191d2f.js",
        "/manifest.webmanifest",
    ):
        assert regex.search(path), path
    for path in ("/assets/index-abc.js", "/api/sw.js", "/index.html"):
        assert not regex.search(path), path


def test_the_rule_is_nested_in_the_root_location_before_the_static_file_rule():
    root = _root_location()
    sw = SW_RULE.search(root)
    assert sw, "the service worker rule must be inside `location /` (#918)"
    static = root.find(STATIC_RULE)
    assert static != -1, "expected the generic static-file rule inside `location /`"
    assert sw.start() < static, (
        "the service worker rule must come before the generic .js rule (#918)"
    )


def test_there_is_only_one_service_worker_rule():
    assert len(SW_RULE.findall(CONF)) == 1


# ---- #3541: the response cache keeps crawlers and repeat visitors off the database --------------------------------


def _location(head: str) -> str:
    """The block's directives, comments removed."""
    i = CONF.find(head)
    assert i != -1, f"no `{head}` block in .huggingface/nginx.conf"
    return re.sub(r"#[^\n]*", "", _block(CONF, i))


def test_cache_zone_lives_in_tmp_and_is_named_api():
    assert re.search(r"proxy_cache_path /tmp/nginx_cache \S+ keys_zone=api:", CONF)
    # A limit_req zone may not share the cache zone's name (nginx -t: "already declared for a different use").
    assert not re.search(r"limit_req_zone \S+ zone=api:", CONF)


def test_api_cache_honours_upstream_and_never_stores_signed_in_or_per_reader_answers():
    api = _location("location /api/ {")
    assert "proxy_cache api;" in api
    assert "proxy_cache_key $scheme$host$request_uri;" in api
    # No proxy_cache_valid: only answers the API marks cacheable (s-maxage) are stored.
    assert "proxy_cache_valid" not in api and "proxy_ignore_headers" not in api
    for directive in ("proxy_cache_bypass", "proxy_no_cache"):
        line = re.search(rf"{directive} ([^;]*);", api).group(1)
        assert "$http_authorization" in line and "$api_no_store" in line, directive
    assert "proxy_cache_lock on;" in api and re.search(
        r"proxy_cache_use_stale [^;]*updating", api
    )
    no_store = re.search(r'"~(\^/api/stance[^"]*)" 1;', CONF).group(1)
    assert re.search(no_store, "/api/stance/packs/p1/results")
    assert re.search(no_store, "/api/stance/packs/p1/choice-results")
    assert not re.search(no_store, "/api/stance/packs/p1")


def test_page_shell_is_cached_by_the_page_uri_but_reaches_browsers_as_no_cache():
    spa = _location("location @spa {")
    assert "proxy_cache api;" in spa
    # The shell's meta depends on X-Original-URI, so the key is the page's URI, not the rewritten /api/spa-shell.
    assert "proxy_cache_key $scheme$host$request_uri;" in spa
    assert "proxy_cache_valid 200 24h;" in spa and "proxy_cache_lock on;" in spa
    assert "proxy_ignore_headers Cache-Control Expires;" in spa
    assert "Set-Cookie" not in spa  # a response that sets a cookie is never stored
    assert "proxy_hide_header Cache-Control;" in spa
    assert (
        'add_header Cache-Control "no-cache, no-store, must-revalidate" always;' in spa
    )
    # A location's own add_header drops the server's, so the security headers must be repeated.
    for header in (
        "Strict-Transport-Security",
        "X-Content-Type-Options",
        "X-Frame-Options",
        "X-Cache-Status",
    ):
        assert f"add_header {header}" in spa, header


def test_sitemaps_are_cached_a_day():
    sm = _location("location ~ ^/sitemap.*\\.xml$ {")
    assert (
        "proxy_cache api;" in sm and "proxy_cache_key $scheme$host$request_uri;" in sm
    )
    assert "proxy_cache_valid 200 24h;" in sm and "proxy_cache_lock on;" in sm
    assert re.search(r"proxy_cache_use_stale [^;]*updating", sm)


def test_cache_status_header_is_sent():
    assert "add_header X-Cache-Status $upstream_cache_status always;" in CONF
