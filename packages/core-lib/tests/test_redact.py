"""#878: credentials never reach a log line."""

from __future__ import annotations

from loguru import logger

from core_lib.redact import MASK, env_secret_values, install_log_redaction, redact_secrets

# Shaped like a Google API key, and not one.
FAKE_GOOGLE_KEY = "AIza" + "Xx0" * 11 + "Zz"

YOUTUBE_ERROR = (
    "YouTube API error for channel UCabc: <HttpError 404 when requesting "
    f"https://youtube.googleapis.com/youtube/v3/playlistItems?playlistId=UUabc&part=snippet&maxResults=10&key={FAKE_GOOGLE_KEY}"
    '&alt=json returned "The playlist identified with the request\'s playlistId parameter cannot be found.">'
)


def test_the_youtube_error_line_loses_its_key_and_keeps_the_rest():
    out = redact_secrets(YOUTUBE_ERROR, known_values=[])
    assert FAKE_GOOGLE_KEY not in out
    assert f"&key={MASK}&alt=json" in out
    assert "playlistId=UUabc" in out and "HttpError 404" in out and "cannot be found" in out


def test_other_credential_parameters_and_headers():
    cases = {
        "GET /v1?api_key=abcdef0123456789&x=1": "GET /v1?api_key=***&x=1",
        "https://h/p?access_token=ya29.a0AfH6SMBx&u=2": "https://h/p?access_token=***&u=2",
        "Authorization: Bearer abcdefghijklmnop.qrstuv": "Authorization: Bearer ***",
        "x-api-key: 9f8e7d6c5b4a39281706": "x-api-key: ***",
        "password=hunter2hunter2 host=db": "password=*** host=db",
    }
    for raw, want in cases.items():
        assert redact_secrets(raw, known_values=[]) == want


def test_recognisable_key_shapes_anywhere_in_the_text():
    text = f"using {FAKE_GOOGLE_KEY} and sk-" + "a1B2" * 6 + " and hf_" + "Zz9" * 8
    out = redact_secrets(text, known_values=[])
    assert out == f"using {MASK} and {MASK} and {MASK}"


def test_ordinary_text_is_left_alone():
    for text in (
        "Loaded 1,234 rows for jurisdiction c-AL-01125",
        "key metrics: 12 of 52",
        "The token count was 4096",
        "https://www.youtube.com/watch?v=ajsME66iXbY&t=120s",
        "",
    ):
        assert redact_secrets(text, known_values=[]) == text


def test_values_of_credential_named_environment_variables():
    env = {
        "YOUTUBE_API_KEY": "plain-looking-value-12345",
        "GEMINI_API_KEY_2": "another-long-secret-value",
        "HF_TOKEN": "tok-abcdefghijkl",
        "POSTGRES_PASSWORD": "short",  # too short to blank safely
        "HOME": "/home/someone/projects",
        "EMPTY_KEY": "",
    }
    values = env_secret_values(env)
    assert values == sorted(values, key=len, reverse=True)
    assert set(values) == {"plain-looking-value-12345", "another-long-secret-value", "tok-abcdefghijkl"}
    out = redact_secrets("auth with plain-looking-value-12345 from /home/someone/projects", known_values=values)
    assert out == "auth with *** from /home/someone/projects"


def test_installed_redaction_covers_every_loguru_message():
    lines: list[str] = []
    install_log_redaction()
    sink_id = logger.add(lines.append, format="{message}")
    try:
        logger.error(YOUTUBE_ERROR)
        logger.info("key={}", FAKE_GOOGLE_KEY)
    finally:
        logger.remove(sink_id)
        logger.configure(patcher=lambda record: None)
    joined = "".join(lines)
    assert FAKE_GOOGLE_KEY not in joined and joined.count(MASK) >= 2


def test_a_looked_up_address_is_never_logged():
    # #244: GET /api/governing-body?address=... must not write the reader's address into an access log or a span.
    line = '127.0.0.1 - "GET /api/governing-body?address=12+Oak+St%2C+Testville%2C+AL+35000 HTTP/1.1" 200'
    out = redact_secrets(line, known_values=[])
    assert "Oak" not in out and "address=***" in out
    assert redact_secrets("/x?state=AL&address=1%20Main&limit=5", known_values=[]) == "/x?state=AL&address=***&limit=5"
    # Only the parameter: a field merely ending in "address" is left alone.
    assert redact_secrets("/x?email_address_count=3", known_values=[]) == "/x?email_address_count=3"
def test_the_access_log_masks_a_readers_zip_and_point():
    """#2375: the nearby-health-centers ZIP and a lat/lon never reach the uvicorn access log."""
    import logging

    from core_lib.redact import RedactingLogFilter, redact_locations

    assert redact_locations("GET /api/health-centers/nearby?zip=35401&limit=3") == (
        f"GET /api/health-centers/nearby?zip={MASK}&limit=3"
    )
    assert redact_locations("/api/homeless-resources?lat=33.2098&lon=-87.5692&tag=health_care") == (
        f"/api/homeless-resources?lat={MASK}&lon={MASK}&tag=health_care"
    )
    # #4258: the geocoder takes a typed address as q=; a search elsewhere keeps its q.
    assert redact_locations("GET /api/geocode/search?q=100%20Example%20St&limit=5") == f"GET /api/geocode/search?q={MASK}&limit=5"
    assert redact_locations("/api/geocode/search?limit=5&q=100+Example+St") == f"/api/geocode/search?limit=5&q={MASK}"
    assert redact_locations("/api/search?q=zoning&state=AL") == "/api/search?q=zoning&state=AL"
    # #2927: the ZIP lookup's ZIP is in its path.
    assert redact_locations('"GET /api/lookup/zip/35401 HTTP/1.1" 200') == f'"GET /api/lookup/zip/{MASK} HTTP/1.1" 200'
    assert redact_locations("/api/lookup/zip/35401-1234") == f"/api/lookup/zip/{MASK}"
    # A parameter that only ends in "zip" (gzip=) or other params stay as they are.
    assert redact_locations("/x?gzip=1&state=AL") == "/x?gzip=1&state=AL"

    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:5000", "GET", "/api/health-centers/nearby?zip=35401&limit=3", "1.1", 200), None,
    )
    assert RedactingLogFilter().filter(record)
    assert record.args[2] == f"/api/health-centers/nearby?zip={MASK}&limit=3"
    assert record.args[4] == 200


def test_default_values_follow_the_environment_and_are_reused(monkeypatch):
    # #4513: the list is built once per environment, not once per line, and a change is still seen.
    from core_lib import redact

    monkeypatch.setenv("TEST_4513_API_KEY", "first-long-secret-value")
    assert redact_secrets("a first-long-secret-value b") == "a *** b"
    calls: list[int] = []
    real = redact.env_secret_values
    monkeypatch.setattr(redact, "env_secret_values", lambda *a, **k: calls.append(1) or real(*a, **k))
    for _ in range(5):
        assert redact_secrets("a first-long-secret-value b") == "a *** b"
    assert calls == []
    monkeypatch.setenv("TEST_4513_API_KEY", "second-long-secret-value")
    assert redact_secrets("first-long-secret-value second-long-secret-value") == "first-long-secret-value ***"
    assert calls == [1]
    monkeypatch.delenv("TEST_4513_API_KEY")
    assert redact_secrets("second-long-secret-value") == "second-long-secret-value"

