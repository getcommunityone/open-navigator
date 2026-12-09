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
    can_overwrite_review,
    normalise_website,
    parse_paste,
    parse_review_lines,
    parse_submission,
)
from ingestion.website_lookup.verify import (
    core_name,
    extract_excerpt,
    extract_title,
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


def test_title_and_excerpt_extraction():
    page = (
        "<html><head><title> Town &amp; Country\n of Lares </title><style>p{x:1}</style></head>"
        "<body><nav>Home Menu</nav><script>var a=1;</script><h1>Welcome</h1><p>Mayor   office\n hours</p></body></html>"
    )
    assert extract_title(page) == "Town & Country of Lares"
    ex = extract_excerpt(page)
    assert ex == "Welcome Mayor office hours"
    assert len(extract_excerpt("<p>" + "word " * 500 + "</p>")) <= 600
    assert len(extract_title("<title>" + "x" * 500 + "</title>")) == 200
    assert extract_title("<p>none</p>") is None and extract_excerpt("<script>x</script>") is None


def test_review_jsonl_validation():
    text = "\n".join(
        [
            '{"jurisdiction_id": "a_1", "verdict": "official", "reason": "city seal"}',
            "",
            '{"jurisdiction_id": "b_2", "verdict": "maybe", "reason": "x"}',
            "not json",
            '{"verdict": "unsure"}',
            '{"jurisdiction_id": "c_3", "verdict": "unsure"}',
        ]
    )
    good, bad = parse_review_lines(text)
    assert good == [("a_1", "official", "city seal"), ("c_3", "unsure", "")]
    assert len(bad) == 3


def test_owner_verdict_is_never_overwritten():
    assert not can_overwrite_review("owner")
    assert can_overwrite_review("claude") and can_overwrite_review(None)


def test_apply_reviews_keeps_owner_and_counts():
    from ingestion.website_lookup.store import apply_reviews

    latest = {"a_1": (10, None), "b_2": (11, "owner"), "c_3": None}

    class Cur:
        def __init__(self):
            self.updates, self._row = [], None

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=()):
            if sql.startswith("SELECT"):
                self._row = latest[params[0]]
            else:
                self.updates.append(params)

        def fetchone(self):
            return self._row

    class Conn:
        cur = Cur()

        def cursor(self):
            return self.cur

    conn = Conn()
    rows = [("a_1", "official", "seal"), ("b_2", "not_official", "x"), ("c_3", "unsure", "")]
    assert apply_reviews(conn, rows) == {"applied": 1, "skipped_owner": 1, "no_answer": 1}
    assert conn.cur.updates == [("official", "seal", 10)]


def test_excerpt_drops_unclosed_style_and_head():
    assert extract_excerpt("<head><title>T</title></head><body>Hola<style>.a{color:red}") == "Hola"
    assert extract_excerpt("<html><style>.a{color:red}") is None


def test_excerpt_skips_head_and_escaped_markup():
    from ingestion.website_lookup.verify import extract_excerpt

    page = "<head><style>body{x:1}" + "a" * 50 + "</style></head><body>0 &lt;div class=\"x\"&gt; Hola Lares</body>"
    assert extract_excerpt(page) == "0 Hola Lares"


def test_remaining_places_drops_covered_and_keeps_order():
    from ingestion.website_lookup.batches import Place
    from ingestion.website_lookup.store import remaining_places

    places = [Place("a_1", "A", "city", "PR"), Place("b_2", "B", "town", "VT"), Place("c_3", "C", "county", "LA")]
    assert [p.jurisdiction_id for p in remaining_places(places, {"b_2"})] == ["a_1", "c_3"]
    assert remaining_places(places, {"a_1", "b_2", "c_3"}) == []


def test_plan_repack_fills_batches_and_empties_the_rest():
    from ingestion.website_lookup.batches import Place
    from ingestion.website_lookup.store import plan_repack

    names = {f"p_{i}": Place(f"p_{i}", f"Place {i}", "town", "WI") for i in range(60)}
    # three batches of 20; only every third place still needs a lookup (20 places)
    batches = [(5, [f"p_{i}" for i in range(20)]), (6, [f"p_{i}" for i in range(20, 40)]),
               (7, [f"p_{i}" for i in range(40, 60)])]
    needs = {f"p_{i}" for i in range(0, 60, 3)}
    plan = plan_repack(batches, needs, names)
    assert [n for n, _ in plan] == [5, 6, 7]
    kept = [p.jurisdiction_id for _, b in plan for p in b]
    assert kept == sorted(needs, key=lambda x: int(x.split("_")[1]))  # old order kept
    assert len(plan[0][1]) > 7 and plan[-1][1] == []  # first batch is full again, the last is emptied
    # running it again on its own output changes nothing
    again = plan_repack([(n, [p.jurisdiction_id for p in b]) for n, b in plan], needs, names)
    assert [[p.jurisdiction_id for p in b] for _, b in again] == [[p.jurisdiction_id for p in b] for _, b in plan]


def test_plan_repack_puts_skipped_places_last_so_batches_ahead_stay():
    from ingestion.website_lookup.batches import Place
    from ingestion.website_lookup.store import plan_repack

    names = {i: Place(i, i.upper(), "town", "WI") for i in ("s_1", "a_2", "b_3")}
    plan = plan_repack([(9, ["a_2", "b_3"])], {"s_1", "a_2", "b_3"}, names, strays=["s_1", "x_answered"])
    assert [p.jurisdiction_id for p in plan[0][1]] == ["a_2", "b_3", "s_1"]
