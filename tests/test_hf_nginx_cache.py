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
    assert "proxy_cache_lock on;" in api
    no_store = re.search(r'"~(\^/api/stance[^"]*)" 1;', CONF).group(1)
    assert re.search(no_store, "/api/stance/packs/p1/results")
    assert re.search(no_store, "/api/stance/packs/p1/choice-results")
    assert not re.search(no_store, "/api/stance/packs/p1")


def test_an_api_copy_is_never_served_older_than_its_header_allows_5947():
    """`proxy_cache_use_stale updating` gave the next visitor an expired copy of any age, up to 7 days: a meeting page after
    a removal request. Without it nginx follows the header's stale-while-revalidate, which the API always sends."""
    api = _location("location /api/ {")
    assert "proxy_cache_use_stale" not in api and "proxy_cache_background_update on;" in api
    assert "Cache-Control" not in api  # the API's own header is not hidden or replaced
    # A directive at a higher level would be inherited here.
    outside = CONF[: CONF.index("location /docs {")]
    assert "proxy_cache_use_stale" not in re.sub(r"#[^\n]*", "", outside)


def test_idle_connections_to_the_api_close_before_uvicorn_closes_them_5947():
    upstream = _location("upstream fastapi_backend {")
    assert int(re.search(r"keepalive_timeout (\d+)s;", upstream).group(1)) < 5  # uvicorn's default
    supervisord = (Path(__file__).resolve().parents[1] / ".huggingface" / "supervisord.conf").read_text()
    assert "--timeout-keep-alive" not in supervisord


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


def _spa_query_map() -> list[tuple[str, str]]:
    """The `map $args $spa_query_no_store` entries, as (pattern, value)."""
    m = re.search(r"map \$args \$spa_query_no_store \{(.*?)\n    \}", CONF, re.DOTALL)
    assert m, "no `map $args $spa_query_no_store` in .huggingface/nginx.conf"
    body = re.sub(r"#[^\n]*", "", m.group(1))
    return re.findall(r'^\s*("[^"]*"|default)\s+("[^"]*"|\S+);', body, re.MULTILINE)


def _spa_query_stored(args: str) -> bool:
    """Whether nginx would write a page shell with this query string to disk (map semantics: exact strings first,
    then regexes in order, else default)."""
    entries = [(p.strip('"'), v.strip('"')) for p, v in _spa_query_map()]
    default = dict(entries)["default"]
    for pattern, value in entries:
        if pattern != "default" and not pattern.startswith("~") and pattern == args:
            return value == ""
    for pattern, value in entries:
        if pattern.startswith("~*") and re.search(pattern[2:], args, re.IGNORECASE):
            return value == ""
        if (
            pattern.startswith("~")
            and not pattern.startswith("~*")
            and re.search(pattern[1:], args)
        ):
            return value == ""
    return default == ""


def test_page_shell_with_a_query_string_is_never_stored():
    # The sign-in redirect lands on /<page>?token=<JWT>&auth=login (api/routes/auth.py), and the shell repeats the
    # query in its seo-rendered meta: a bearer token must never sit in /tmp/nginx_cache. Nor a typed search.
    spa = _location("location @spa {")
    for directive in ("proxy_cache_bypass", "proxy_no_cache"):
        line = re.search(rf"{directive} ([^;]*);", spa)
        assert line and "$spa_query_no_store" in line.group(1), directive
    for args in (
        "token=eyJFAKE.JWT.sig&auth=login&auth_method=google",
        "auth=login&token=x",
        "error=access_denied",
        "q=123+Main+St+Springfield",
        "state=AL&token=x",
        "state=AL&q=x",
        "state=ALABAMA",
        "uri=/x",
    ):
        assert not _spa_query_stored(args), args


def test_page_shell_without_a_query_or_with_only_a_sitemap_state_is_stored():
    for args in ("", "state=AL", "state=tx"):
        assert _spa_query_stored(args), args


def test_degraded_answers_are_not_kept_a_day():
    # The API marks a shell without its own meta, or a sitemap missing sections, with X-Accel-Expires: 60. nginx
    # honours that over proxy_cache_valid unless it is listed in proxy_ignore_headers.
    for head in ("location @spa {", "location ~ ^/sitemap.*\\.xml$ {"):
        ignored = re.search(r"proxy_ignore_headers ([^;]*);", _location(head)).group(1)
        assert "X-Accel-Expires" not in ignored, head
    assert not re.search(r"proxy_ignore_headers [^;]*X-Accel-Expires", CONF)
