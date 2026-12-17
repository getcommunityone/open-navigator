"""POST /api/chat/meetings (#630) — mocked DB + LLM."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import chat_meetings as chat

PATH = "/api/chat/meetings"


class _Row(dict):
    pass


class _Conn:
    def __init__(self, rows=None, segment_row=None):
        self.rows = [_Row(r) for r in (rows or [])]
        self.segment_row = _Row(segment_row) if segment_row is not None else None
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.rows

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.segment_row


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture(autouse=True)
def _reset_limits(monkeypatch, tmp_path):
    # The model call is mocked in these tests; the provider only has to look configured (#916).
    # An empty ant config dir, so the machine's own `ant auth login` profile can't count (#2221).
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path / "ant"))
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_PROFILE", raising=False)
    monkeypatch.delenv("CHAT_PROVIDER", raising=False)
    monkeypatch.delenv("CHAT_MODEL", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "placeholder-for-tests")
    chat.clear_chat_rate_limits()
    yield
    chat.clear_chat_rate_limits()


def _token(sub: str = "1") -> str:
    from api.auth import create_access_token

    return create_access_token({"sub": sub})


_SIGNED_IN = {"Authorization": f"Bearer {_token()}"}


@pytest.fixture
def post(monkeypatch):
    def _post(
        conn: _Conn,
        body: dict[str, Any],
        *,
        llm_text: str = "Based on the Madison meeting summary, …",
        llm: Any = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(chat, "get_db_pool", pool)
        monkeypatch.setattr(
            chat,
            "_call_chat_model",
            llm or (lambda system, user: (llm_text, "claude-haiku-5-5", 900, 200, 0.00019)),
        )

        app = FastAPI()
        app.include_router(chat.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://t"
            ) as c:
                # The chat requires sign-in (#1049): a signed-in user unless a test passes its own headers.
                return await c.post(PATH, json=body, headers=_SIGNED_IN if headers is None else headers)

        return asyncio.run(go())

    return _post


def _meeting_row(**kw) -> dict[str, Any]:
    base = dict(
        event_meeting_id=5238,
        body_name="Common Council",
        jurisdiction_name="Madison",
        state="Wisconsin",
        state_code="WI",
        city="Madison",
        iso_date="2026-04-21",
        meeting_summary="Council discussed water rates and a fluoride petition.",
        agenda_summary="Water, fluoride",
        video_id="Sk0m1dHUJjg",
    )
    base.update(kw)
    return base


def test_summaries_path_returns_citations(post):
    resp = post(_Conn(rows=[_meeting_row()]), {"question": "fluoride in Madison"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "summaries"
    assert data["found"] is True
    assert data["citations"][0]["title"] == "Common Council"
    assert data["citations"][0]["date"] == "2026-04-21"
    assert data["citations"][0]["url"] == "/meetings/5238"


def test_no_meetings_found_false_no_llm_needed(post, monkeypatch):
    calls = {"n": 0}

    def boom(*_a, **_k):
        calls["n"] += 1
        raise AssertionError("LLM should not run when search is empty")

    monkeypatch.setattr(chat, "_call_chat_model", boom)
    resp = post(_Conn(rows=[]), {"question": "zzz-no-match-term"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["found"] is False
    assert data["citations"] == []
    assert calls["n"] == 0


def test_rate_limit_min_interval(post):
    conn = _Conn(rows=[_meeting_row()])
    assert post(conn, {"question": "budget"}).status_code == 200
    assert post(conn, {"question": "budget again"}).status_code == 429


def test_spend_cap_returns_503(post, monkeypatch):
    monkeypatch.setattr(chat, "_DAILY_SPEND_CAP_USD", 0.0001)
    chat._spend_by_utc_day[chat._utc_day_key()] = 0.0001
    assert post(_Conn(rows=[_meeting_row()]), {"question": "taxes"}).status_code == 503


def test_filter_topic_passages_caps_and_matches():
    cues = [
        chat.TranscriptCue(start=1.0, text="Opening remarks"),
        chat.TranscriptCue(start=10.0, text="We will discuss fluoride levels today"),
        chat.TranscriptCue(start=20.0, text="Unrelated zoning"),
        chat.TranscriptCue(start=30.0, text="Fluoride again in public comment"),
    ]
    passages = chat.filter_topic_passages(cues, "fluoride", char_cap=500)
    assert len(passages) == 2
    huge = [chat.TranscriptCue(start=float(i), text="fluoride " + ("x" * 200)) for i in range(200)]
    capped = chat.filter_topic_passages(huge, "fluoride", char_cap=500)
    assert sum(len(p) for p in capped) <= 550
    assert len(capped) < len(huge)


def test_passages_path(post):
    segs = [
        {"s": 10, "t": "Council debated fluoride in the water supply"},
        {"s": 99, "t": "Adjournment"},
    ]
    resp = post(
        _Conn(rows=[], segment_row={"segments": segs}),
        {
            "question": "What did they say about fluoride?",
            "detail_video_id": "Sk0m1dHUJjg",
            "detail_topic": "fluoride",
        },
        llm_text="At 10s they debated fluoride in the water supply.",
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "passages"
    assert data["found"] is True
    assert data["citations"][0]["video_id"] == "Sk0m1dHUJjg"


# --- #848: Claude Haiku by default, Gemini by choice -------------------------------------------------------------


def test_provider_defaults_to_anthropic_and_rejects_unknown(monkeypatch):
    monkeypatch.delenv("CHAT_PROVIDER", raising=False)
    assert chat.chat_provider() == "anthropic"
    monkeypatch.setenv("CHAT_PROVIDER", " Gemini ")
    assert chat.chat_provider() == "gemini"
    monkeypatch.setenv("CHAT_PROVIDER", "openai")
    with pytest.raises(ValueError):
        chat.chat_provider()


def test_chat_model_call_goes_to_the_chosen_provider(monkeypatch):
    seen: list[str] = []
    monkeypatch.setattr(chat, "_call_claude", lambda s, u: seen.append("claude") or ("a", "m", 1, 1, None))
    monkeypatch.setattr(chat, "_call_gemini", lambda s, u: seen.append("gemini") or ("a", "m", 1, 1, None))
    monkeypatch.delenv("CHAT_PROVIDER", raising=False)
    chat._call_chat_model("sys", "user")
    monkeypatch.setenv("CHAT_PROVIDER", "gemini")
    chat._call_chat_model("sys", "user")
    assert seen == ["claude", "gemini"]


def test_claude_call_uses_haiku_and_a_sourced_price(monkeypatch):
    from llm.claude import text_client

    captured: dict[str, Any] = {}

    def fake(**kwargs):
        captured.update(kwargs)
        return text_client.ClaudeTextResult("Answer.", 900, 200, 0, "end_turn")

    monkeypatch.setattr(text_client, "call_claude_text", fake)
    monkeypatch.delenv("CHAT_MODEL", raising=False)
    text, model, in_tok, out_tok, usd = chat._call_claude("sys", "user")
    assert (text, model, in_tok, out_tok) == ("Answer.", "claude-haiku-5-5", 900, 200)
    assert captured == {"model": "claude-haiku-5-5", "system": "sys", "user_text": "user"}
    # 900 input at $0.10 and 200 output at $0.50 per 1M tokens, from prices.yaml.
    assert usd == pytest.approx(0.00019)
    monkeypatch.setenv("CHAT_MODEL", "claude-sonnet-5-5")
    assert chat._call_claude("sys", "user")[1] == "claude-sonnet-5-5"


def test_a_model_without_a_price_has_no_cost_estimate():
    assert chat._estimate_cost_usd("no-such-model", 900, 200) is None
    assert chat._estimate_cost_usd("claude-haiku-5-5", None, 200) is None


def test_a_refusal_is_a_502_not_an_answer(post):
    def refuse(system, user):
        from llm.claude.text_client import ClaudeRefusalError

        raise ClaudeRefusalError("general_harms")

    r = post(_Conn(rows=[_meeting_row()]), {"question": "fluoride in Madison"}, llm=refuse)
    assert r.status_code == 502
    assert "answer" not in r.json()


# --- #916: the live chat failed for every question and nobody could tell why --------------------


def _get_status() -> httpx.Response:
    app = FastAPI()
    app.include_router(chat.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/chat/status")

    return asyncio.run(go())


def test_without_the_provider_key_the_chat_says_it_is_not_set_up_and_calls_no_model(post, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    called = []
    r = post(
        _Conn(rows=[_meeting_row()]),
        {"question": "fluoride in Madison"},
        llm=lambda s, u: called.append(1) or ("a", "m", 1, 1, None),
    )
    assert r.status_code == 503
    assert r.json()["detail"] == "Chat is not set up on this site yet."
    assert called == []


def test_a_question_that_finds_no_meetings_still_answers_without_a_key(post, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = post(_Conn(rows=[]), {"question": "nothing matches this"})
    assert r.status_code == 200
    assert r.json()["found"] is False


def test_status_reports_provider_model_and_whether_the_key_is_set(monkeypatch):
    body = _get_status().json()
    assert body == {"provider": "anthropic", "model": "claude-haiku-5-5", "configured": True}

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    body = _get_status().json()
    assert body["configured"] is False
    assert set(body) == {"provider", "model", "configured"}


def test_the_missing_setting_names_the_variable_and_never_a_value(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "   ")
    assert chat.chat_missing_setting() == "ANTHROPIC_API_KEY (or ant auth login)"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "placeholder-for-tests")
    assert chat.chat_missing_setting() is None


def test_an_ant_login_profile_sets_up_the_chat_without_a_key(monkeypatch, tmp_path):
    """#2221: `ant auth login` stores a profile the SDK signs in with; the chat counts it."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    ant = tmp_path / "ant"
    (ant / "credentials").mkdir(parents=True)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(ant))
    assert chat.chat_missing_setting() == "ANTHROPIC_API_KEY (or ant auth login)"
    (ant / "active_config").write_text("work\n")
    (ant / "credentials" / "work.json").write_text("{}")
    assert chat.chat_missing_setting() is None
    # A named profile that has no credentials file doesn't count.
    monkeypatch.setenv("ANTHROPIC_PROFILE", "other")
    assert chat.chat_missing_setting() == "ANTHROPIC_API_KEY (or ant auth login)"


# --- #922: a question asked as a sentence found no meetings ---------------------------------------


class _SeqConn(_Conn):
    """A connection whose successive fetches return the given result sets in order."""

    def __init__(self, results):
        super().__init__(rows=[])
        self.results = [[_Row(r) for r in rows] for rows in results]

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.results.pop(0) if self.results else []


def test_search_terms_keep_the_topic_and_drop_question_and_civic_words():
    assert chat.chat_search_terms("What did councils say about data centers?") == ["data", "centers"]
    assert chat.chat_search_terms("data centers in Tuscaloosa") == ["data", "centers", "tuscaloosa"]
    assert chat.chat_search_terms('Anything on "tax abatement" lately?') == ["tax abatement"]
    assert chat.chat_search_terms("what happened?") == []
    assert chat.chat_search_terms("") == []
    assert len(chat.chat_search_terms("a1 b2 c3 d4 e5 f6 g7 h8 i9 j10")) == 8
    assert chat.chat_search_terms("water water WATER rates") == ["water", "rates"]


def test_a_question_that_matches_as_typed_runs_one_search(post):
    conn = _Conn(rows=[_meeting_row()])
    r = post(conn, {"question": "fluoride"})
    assert r.json()["match"] == "exact"
    assert len(conn.calls) == 1


def test_a_sentence_widens_to_all_terms_only_after_the_typed_search_finds_nothing(post):
    conn = _SeqConn([[], [_meeting_row()]])
    r = post(conn, {"question": "What did councils say about fluoride petitions?"})
    body = r.json()
    assert r.status_code == 200 and body["found"] is True
    assert body["match"] == "all_terms"
    assert len(conn.calls) == 2
    wide_sql, wide_params = conn.calls[1]
    # Each term travels as its own parameter; none of the question's text is in the SQL.
    assert wide_params[:2] == ("fluoride", "petitions")
    assert "fluoride" not in wide_sql and "petitions" not in wide_sql
    # One combined query, ANDed, used for the meeting text and for the decision lookup (#926).
    assert "plainto_tsquery('english', $1) && plainto_tsquery('english', $2)" in wide_sql
    assert "unnest(" not in wide_sql


def test_it_widens_to_any_term_last_and_tells_the_model_the_match_was_loose(post):
    seen = {}

    def llm(system, user):
        seen["user"] = user
        return ("Only the Madison meeting mentions fluoride.", "claude-haiku-5-5", 10, 10, 0.0)

    conn = _SeqConn([[], [], [_meeting_row()]])
    r = post(conn, {"question": "fluoride or data centers?"}, llm=llm)
    assert r.json()["match"] == "any_term"
    assert len(conn.calls) == 3
    assert "plainto_tsquery('english', $1) || plainto_tsquery('english', $2)" in conn.calls[2][0]
    assert "no meeting matched every word" in seen["user"]
    assert "fluoride, data, centers" in seen["user"]


def test_one_content_word_does_not_run_the_any_term_search(post):
    conn = _SeqConn([[], []])
    r = post(conn, {"question": "What about fluoridation?"})
    assert r.json()["found"] is False and r.json()["match"] is None
    assert len(conn.calls) == 2


def test_a_question_with_no_content_words_keeps_the_single_typed_search(post):
    conn = _SeqConn([[]])
    r = post(conn, {"question": "what happened?"})
    assert r.json()["found"] is False
    assert len(conn.calls) == 1


def test_the_combined_text_query_uses_parameter_numbers_only():
    assert chat._chat_terms_tsquery_sql(3, 2, every=True) == (
        "(plainto_tsquery('english', $3) && plainto_tsquery('english', $4))"
    )
    assert chat._chat_terms_tsquery_sql(1, 1, every=False) == "(plainto_tsquery('english', $1))"


def _request(headers: dict[str, str] | None = None, ip: str = "203.0.113.7"):
    from starlette.requests import Request

    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "headers": raw, "client": (ip, 1234), "method": "POST", "path": "/"})


def test_visitor_key_is_the_user_when_signed_in() -> None:
    """#1049: a signed-in user is one bucket, whatever device or cookie."""
    token = _token("42")
    a = chat._visitor_key(_request({"Authorization": f"Bearer {token}"}, ip="198.51.100.1"))
    b = chat._visitor_key(_request({"Authorization": f"Bearer {token}", "Cookie": "on_chat_sid=x"}, ip="198.51.100.2"))
    assert a == b == "user:42"


def test_chat_requires_sign_in(post) -> None:
    """#1049: no token, or a bad one, is a 401 and never reaches the model."""
    conn = _Conn(rows=[_meeting_row()])
    calls = {"n": 0}

    def llm(system, user):
        calls["n"] += 1
        return ("x", "m", 1, 1, 0.0)

    r = post(conn, {"question": "budget"}, headers={}, llm=llm)
    assert r.status_code == 401 and "Sign in" in r.json()["detail"]
    assert post(conn, {"question": "budget"}, headers={"Authorization": "Bearer not-a-token"}, llm=llm).status_code == 401
    assert calls["n"] == 0


def test_hourly_limit_per_user(monkeypatch) -> None:
    monkeypatch.setattr(chat, "_MIN_INTERVAL_SECONDS", 0)
    monkeypatch.setattr(chat, "_BURST_PER_5MIN", 100)
    monkeypatch.setattr(chat, "_RATE_PER_HOUR", 2)
    chat._check_rate_limit("user:1")
    chat._check_rate_limit("user:1")
    with pytest.raises(chat.HTTPException) as e:
        chat._check_rate_limit("user:1")
    assert e.value.status_code == 429 and "Hourly" in e.value.detail
    chat._check_rate_limit("user:2")


def test_daily_cap_per_visitor(monkeypatch) -> None:
    monkeypatch.setattr(chat, "_MIN_INTERVAL_SECONDS", 0)
    monkeypatch.setattr(chat, "_BURST_PER_5MIN", 100)
    monkeypatch.setattr(chat, "_USER_PER_DAY", 2)
    chat._check_rate_limit("user:7")
    chat._check_rate_limit("user:7")
    with pytest.raises(chat.HTTPException) as e:
        chat._check_rate_limit("user:7")
    assert "Daily" in e.value.detail
    chat._check_rate_limit("user:8")  # someone else is unaffected


# --- #4283: "how many videos are on this site?" is answered from our totals, not from five meetings ---------------


class _CountConn(_Conn):
    """Answers the totals queries; ``places`` are the rows a place name finds."""

    def __init__(self, totals=None, places=(), counts=(0, 0), fail=False):
        super().__init__(rows=[])
        self.totals, self.places, self.counts, self.fail = totals, [_Row(p) for p in places], list(counts), fail

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return self.places if "min(jurisdiction_name)" in sql else []

    async def fetchrow(self, sql, *params):
        self.calls.append((sql, params))
        if self.fail:
            raise RuntimeError("no such table")
        return _Row(self.totals)

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return "Tuscaloosa County" if "SELECT county " in sql else self.counts.pop(0)


_TOTALS = dict(meetings=343338, governments=2781, states=51, includes_dc=True)


@pytest.fixture(autouse=True)
def _fresh_counts():
    from api.chat_site_counts import clear_site_count_cache

    clear_site_count_cache()
    yield
    clear_site_count_cache()


def _no_model(*_a, **_k):
    raise AssertionError("a count needs no model call")


@pytest.mark.parametrize(
    "question",
    [
        "how many videos are there on this site",
        "How many transcripts do you have?",
        "What's the total number of recorded meetings?",
        "how many recordings are on the site in the US",
    ],
)
def test_a_count_of_the_site_uses_our_totals_and_no_model(post, monkeypatch, question):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)  # nothing to pay for, so no key is needed
    data = post(_CountConn(_TOTALS), {"question": question}, llm=_no_model).json()
    assert data["mode"] == "site_count" and data["found"] is True and data["citations"] == [] and data["usage"] is None
    assert data["answer"] == (
        "We hold **343,338 recorded meetings**, each with a transcript, "
        "from at least 2,781 local governments in 50 states and DC."
    )


def test_the_count_names_the_place_filter_in_effect(post):
    conn = _CountConn(dict(meetings=550, governments=1, states=1, includes_dc=False))
    data = post(conn, {"question": "how many videos are there", "state": "AL", "city": "Tuscaloosa"}, llm=_no_model).json()
    assert data["answer"] == "We hold **550 recorded meetings** for Tuscaloosa, Alabama, each with a transcript."
    assert conn.calls[-1][1] == ("AL", "Tuscaloosa")


def test_the_county_filter_counts_the_county(post):
    conn = _CountConn(dict(meetings=900, governments=4, states=1, includes_dc=False))
    data = post(conn, {"question": "how many meetings", "state": "AL", "county_fips": "01125"}, llm=_no_model).json()
    assert data["answer"] == "We hold **900 recorded meetings** for Tuscaloosa County, Alabama, each with a transcript."


def test_summaries_are_counted_by_who_wrote_them(post):
    data = post(_CountConn(counts=(7627, 64581)), {"question": "how many summaries are there"}, llm=_no_model).json()
    assert data["answer"] == (
        "**7,627 meetings have** our own AI summary, and **64,581 have** one from Open Publica. Some meetings have both."
    )


def test_a_place_named_in_the_question_is_the_scope(post):
    conn = _CountConn(
        dict(meetings=42, governments=1, states=1, includes_dc=False), places=[{"state_code": "AL", "name": "Athens"}]
    )
    data = post(conn, {"question": "how many videos are there for athens, Alabama?"}, llm=_no_model).json()
    assert "for Athens, Alabama" in data["answer"]


def test_a_shared_place_name_asks_for_the_state(post):
    conn = _CountConn(places=[{"state_code": s, "name": "Athens"} for s in ("AL", "GA", "OH")])
    data = post(conn, {"question": "how many meetings in Athens"}, llm=_no_model).json()
    assert data["answer"] == "We record more than one place called Athens. Add the state and ask again."


def test_a_total_we_cannot_read_is_never_a_zero_or_a_guess(post):
    from api.chat_site_counts import CANT_COUNT

    data = post(_CountConn(fail=True), {"question": "how many videos are on this site"}, llm=_no_model).json()
    assert data["answer"] == CANT_COUNT and data["found"] is False


@pytest.mark.parametrize(
    "question",
    [
        "how many meetings discussed fluoride",
        "how many people spoke about data centers",
        "how many videos were added today",
        "how many cities have banned data centers",
        "what did councils say about water",
        "number of votes against the budget",
    ],
)
def test_a_count_about_a_topic_still_goes_to_the_model(post, question):
    class Both(_CountConn):
        async def fetch(self, sql, *params):
            return [] if "min(jurisdiction_name)" in sql else [_Row(_meeting_row())]

    data = post(Both(_TOTALS), {"question": question}).json()
    assert data["mode"] == "summaries"


def test_the_model_is_told_it_cannot_give_a_total():
    assert "you can't count that from a few meetings" in chat._SYSTEM_SUMMARIES
    assert chat.CHAT_PROMPT_VERSION == "2026-12-17.1"


@pytest.mark.parametrize(
    "question, kind, state, rest",
    [
        ("how many towns are in Alabama", "governments", "AL", ""),
        ("how many Alabama meetings do you have", "recordings", "AL", ""),
        ("how many videos in West Virginia", "recordings", "WV", ""),
        ("how many videos for St. Louis, MO", "recordings", "MO", "St. Louis"),
        ("how many videos are there for me", "recordings", None, ""),
        ("how many decisions have summaries", "summaries", None, ""),
    ],
)
def test_reading_the_count_question(question, kind, state, rest):
    from api.chat_site_counts import parse_count_question

    q = parse_count_question(question)
    assert (q.kind, q.state_code, q.rest) == (kind, state, rest)
