"""Pure-function tests for the Google website lookup (#2766). No network, no database."""

from urllib.parse import quote_plus

from ingestion.website_lookup.batches import (
    PROMPT_HEADER,
    Place,
    build_prompt,
    fix_mojibake,
    make_batches,
    place_line,
    sort_places,
)
from ingestion.website_lookup.store import (
    normalise_website,
    parse_paste,
    parse_submission,
)
from ingestion.website_lookup.verify import (
    core_name,
    host_of,
    is_denied,
    name_in_text,
    precheck,
    shared_hosts,
)


def test_parse_fences_prose_and_unknown():
    text = "Here you go:\n```csv\na_1,example.gov\nb_2,\nzz_9, https://x.org/\n```\nHope that helps!"
    got = {a.jurisdiction_id: a for a in parse_submission(text, ["a_1", "b_2"])}
    assert (
        got["a_1"].website_url == "https://example.gov"
        and got["a_1"].check_status == "pending"
    )
    assert got["b_2"].check_status == "blank"
    assert got["zz_9"].check_status == "rejected:unknown_id"
    assert parse_paste("no csv here, at all") == []


def test_latest_line_wins_in_paste():
    got = parse_submission("a_1,one.gov\na_1,two.gov", ["a_1"])
    assert [a.website_url for a in got] == ["https://two.gov"]


def test_normalise():
    assert normalise_website("www.a.gov/") == "https://www.a.gov"
    assert normalise_website("http://a.gov/x/") == "http://a.gov/x"
    assert normalise_website("") is None


def test_mojibake():
    assert fix_mojibake("BayamÃ³n") == "Bayamón"
    assert fix_mojibake("Plain") == "Plain"
    assert fix_mojibake("Â bad Ã") == "Â bad Ã"


def test_place_line_and_batching():
    assert place_line(Place("t_1", "Foo", "town", "NH")) == "t_1,Foo town/township, NH"
    assert (
        place_line(Place("c_1", "Bar County", "county", "AL")) == "c_1,Bar County, AL"
    )
    places = [
        Place(f"city_{i:05d}", f"Placename {i}", "city", "AL") for i in range(500)
    ]
    batches = make_batches(places)
    assert len(batches) > 1
    assert [p for b in batches for p in b] == places
    for b in batches:
        assert len(quote_plus(build_prompt(b))) <= 1900
    assert build_prompt(batches[0]).startswith(PROMPT_HEADER)


def test_ordering():
    ps = [
        Place("t", "T", "town", "A"),
        Place("c1", "C1", "city", "A"),
        Place("c2", "C2", "city", "A"),
        Place("k", "K", "county", "A"),
    ]
    pop = {"t": 9999, "c1": 10, "c2": 500, "k": 1}
    assert [p.jurisdiction_id for p in sort_places(ps, pop)] == ["k", "c2", "c1", "t"]


def test_shared_host_and_deny_rules():
    shared = shared_hosts(
        {"a": "https://www.nyc.gov", "b": "https://nyc.gov/x", "c": "https://c.gov"}
    )
    assert shared == {"nyc.gov"}
    assert precheck("https://nyc.gov", shared).status == "rejected:shared_host"
    assert precheck("https://www.pr.gov/x", set()).status == "rejected:directory"
    assert precheck("https://en.wikipedia.org/w", set()).status == "rejected:directory"
    assert precheck("https://okcounties.org/a", set()).status == "rejected:directory"
    assert precheck(None, set()).status == "blank"
    assert precheck("https://c.gov", shared) is None
    assert not is_denied("notpr.gov") and host_of("https://WWW.A.gov/x") == "a.gov"


def test_name_matching():
    assert core_name("Bayamón Municipio") == "bayamon"
    assert core_name("Kings County") == "kings"
    assert name_in_text("San Juan Municipio", "Welcome to SAN JUAN city hall")
    assert name_in_text("Bayamón Municipio", "<h1>Municipio de Bayamon</h1>")
    assert not name_in_text("Kings County", "New York City")


def test_portal_subdomain_is_not_denied():
    from ingestion.website_lookup.verify import is_denied

    assert is_denied("pr.gov")
    assert not is_denied("lares.pr.gov")
    assert is_denied("en.wikipedia.org")


def test_name_match_repairs_mojibake_and_entities():
    from ingestion.website_lookup.verify import name_in_text

    assert name_in_text("Bayam\u00c3\u00b3n municipio", "Municipio de Bayam&oacute;n")
    assert name_in_text("R\u00c3\u00ado Grande municipio", "Bienvenidos a Río Grande")


def test_bot_check_page_is_detected():
    from ingestion.website_lookup.verify import is_bot_check

    assert is_bot_check("<html><title>One moment, please...</title> Ponce</html>")
    assert not is_bot_check("<title>Municipio de Ponce</title><p>Alcaldía</p>")
