"""ingestion.shelters.womenshelters: link extraction, listing parse, privacy, progress (#2288)."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime

from ingestion.shelters import womenshelters as w

HOME = """
<html><body>
<a href="https://www.womenshelters.org/sta/alabama">Alabama</a>
<a href="https://www.womenshelters.org/sta/alaska">Alaska</a>
<a href="/sta/alabama">again</a>
<a href="https://www.womenshelters.org/det/featured_one">Featured</a>
<a href="https://www.womenshelters.org/art/about">About</a>
</body></html>
"""

STATE = """
<a href="https://www.womenshelters.org/cit/al-anniston">Anniston</a>
<a href="https://www.womenshelters.org/cit/al-bessemer">Bessemer</a>
<a href="https://www.womenshelters.org/cit/ak-juneau">Juneau (sidebar)</a>
<a href="https://www.womenshelters.org/cit/al-anniston">dup</a>
"""

CITY = """
<a href="https://www.womenshelters.org/det/2nd_chance_inc"><img src="x.jpg"></a>
<h3><a href="https://www.womenshelters.org/det/2nd_chance_inc">2nd Chance Inc. - Anniston</a></h3>
<a href="https://www.womenshelters.org/det/grace-place-oxford">Grace Place</a>
<a href="https://www.womenshelters.org/cit/al-oxford">Oxford</a>
"""

_ADDR = base64.b64encode(b"P.O. Box 2714").decode()

DET = f"""
<html><head><title>2nd Chance Inc.</title>
<meta name="description" content="2nd Chance Inc., Anniston, AL provides a women's shelter." />
</head><body>
<section class="page-title"><h1>Women's Shelters</h1></section>
<section class="widget widget-text">
  <div class="widget-title">Contact</div>
  <p><div><img src="https://www.womenshelters.org/address.php?address={_ADDR}jliafcew8o3@@14" /></div>
  <div>Anniston, AL - 36202</div>
  <a href="tel:+(256) 236-7381">(256) 236-7381</a>
  <br />Fax Number:  256-236-1614
</section>
<section class="widget widget-follow"><ul>
  <li><a href="http://www.2ndchanceinc.org" target="_blank"><i class="fa fa-globe"></i>Website</a></li>
  <li><a href="mailto:2ndChance@cableone.net"><i class="fa fa-envelope"></i>Email</a></li>
  <li><a href="https://www.facebook.com/2ndChanceInc"><i class="fa fa-facebook"></i>Facebook</a></li>
</ul></section>
<section>
  <div class="widget-title">2nd Chance Inc.</div>
  <div class="wpb_text_column"><div class="wpb_wrapper">
    <img src="https://www.womenshelters.org/gallery/2354_x.jpg" class="alignleft">
    <p>Safe shelter for victims.<br /><br /><br />Shelter Services:<br /><br /> 24 Hour Crisis LineCourt Advocacy</p>
  </div></div>
</section>
<section class="widget widget-appointment">
  <div class="widget-title">2nd Chance Inc. Community Questionnaire</div>
  <form action="https://www.womenshelters.org/questions.php" method="post">
    <input type="hidden" name="listing_id" value="2354"/>
    <b>Is this shelter safe?</b>
  </form>
  <div class="qa_answer">ANSWERBYVISITOR text<br/><span> posted Jan 6, 2021</span></div>
</section>
<section class="widget comments"><ul><li><div class="text">
  <div class="author"><span>User</span> 2018-11-09</div>
  <p>COMMENTERSTUFF bamarl62@gmail.com</p></div></li></ul></section>
<form action="https://www.womenshelters.org/comment_add.php" method="post">
  <input type="hidden" name="listing_id" value="2354"/>
  <input type="hidden" name="user_id" value="USERID999" />
</form>
</body></html>
"""


def test_state_links():
    assert w.extract_state_links(HOME) == ["alabama", "alaska"]


def test_city_links_filtered_by_state_code():
    assert w.extract_city_links(STATE) == ["al-anniston", "al-bessemer", "ak-juneau"]
    assert w.extract_city_links(STATE, "al") == ["al-anniston", "al-bessemer"]
    assert w._state_code_of(w.extract_city_links(STATE)) == "al"


def test_listing_links_deduped_and_ordered():
    assert w.extract_listing_links(CITY) == ["2nd_chance_inc", "grace-place-oxford"]
    assert w.extract_listing_links(HOME) == ["featured_one"]


def test_parse_listing_fields():
    r = w.parse_listing(DET, "2nd_chance_inc")
    assert r["listing_id"] == 2354
    assert r["slug"] == "2nd_chance_inc"
    assert r["page_url"] == "https://www.womenshelters.org/det/2nd_chance_inc"
    assert r["name"] == "2nd Chance Inc."
    assert r["street"] is None  # the address image is never decoded
    assert (r["city"], r["state"], r["zip"]) == ("Anniston", "AL", "36202")
    assert r["phone"] == "(256) 236-7381"
    assert r["fax"] == "256-236-1614"
    assert r["website"] == "http://www.2ndchanceinc.org"
    assert r["email"] == "2ndChance@cableone.net"
    assert r["social_links"] == ["https://www.facebook.com/2ndChanceInc"]
    assert r["description"].startswith("Safe shelter for victims.")
    assert r["services_text"] == "24 Hour Crisis LineCourt Advocacy"
    assert r["image_url"].endswith("2354_x.jpg")
    assert r["latitude"] is None and r["longitude"] is None


def test_visitor_content_is_excluded():
    blob = json.dumps(w.parse_listing(DET, "2nd_chance_inc"))
    for leak in (
        "COMMENTERSTUFF",
        "bamarl62",
        "ANSWERBYVISITOR",
        "USERID999",
        "Is this shelter safe",
    ):
        assert leak not in blob


def test_coordinates_when_page_has_them():
    html = DET.replace(
        "</body>", '<div data-lat="33.6598" data-lng="-85.8316"></div></body>'
    )
    r = w.parse_listing(html, "x")
    assert (r["latitude"], r["longitude"]) == ("33.6598", "-85.8316")


def test_bronze_rows_keyed_by_listing_id_and_skip_missing_id():
    now = datetime.now(UTC)
    rows = w.bronze_rows(
        [
            {"listing_id": 1, "slug": "a", "page_url": "u1", "name": "old"},
            {"listing_id": 1, "slug": "a", "page_url": "u1", "name": "new"},
            {"listing_id": None, "slug": "b", "page_url": "u2"},
        ],
        seen_at=now,
    )
    assert len(rows) == 1
    assert rows[0][0] == 1 and json.loads(rows[0][2])["name"] == "new"


def test_progress_roundtrip_and_damaged_file(tmp_path):
    p = tmp_path / "sub" / "p.json"
    assert w.load_progress(p) == {
        "states_done": [],
        "state_cities": {},
        "cities_done": [],
        "landed": [],
    }
    prog = w.load_progress(p)
    prog["landed"].append("a")
    w.save_progress(p, prog)
    assert w.load_progress(p)["landed"] == ["a"]
    p.write_text("{not json")
    assert w.load_progress(p)["landed"] == []


class _FakeFetcher:
    def __init__(self, pages):
        self.pages, self.calls = pages, []

    def get(self, url):
        self.calls.append(url)
        return self.pages.get(url)


def _pages():
    b = w.BASE_URL
    return {
        f"{b}/sta/alabama": STATE,
        f"{b}/cit/al-anniston": CITY,
        f"{b}/cit/al-bessemer": '<a href="/det/third">t</a>',
        f"{b}/det/2nd_chance_inc": DET,
        f"{b}/det/grace-place-oxford": DET.replace("2354", "2355"),
        f"{b}/det/third": DET.replace("2354", "2356"),
    }


def test_crawl_resumes_without_refetching_landed_or_done():
    prog = w.load_progress(__import__("pathlib").Path("/nonexistent"))
    landed: list[dict] = []
    f = _FakeFetcher(_pages())
    stats = w.crawl(
        f,
        prog,
        states=["alabama"],
        max_listings=2,
        land=landed.extend,
        save=lambda: None,
    )
    assert stats["limit_hit"] and stats["listings_fetched"] == 2
    assert prog["landed"] == ["2nd_chance_inc", "grace-place-oxford"]
    assert prog["cities_done"] == ["al-anniston"]  # Bessemer hit the limit

    f2 = _FakeFetcher(_pages())
    stats = w.crawl(
        f2,
        prog,
        states=["alabama"],
        max_listings=0,
        land=landed.extend,
        save=lambda: None,
    )
    assert not stats["limit_hit"]
    det_calls = [c for c in f2.calls if "/det/" in c]
    assert det_calls == [f"{w.BASE_URL}/det/third"]  # already-landed slugs skipped
    assert f"{w.BASE_URL}/sta/alabama" not in f2.calls  # cities were cached in progress
    assert prog["states_done"] == ["alabama"]
    assert sorted(prog["cities_done"]) == ["al-anniston", "al-bessemer"]
    assert {r["listing_id"] for r in landed} == {2354, 2355, 2356}

    f3 = _FakeFetcher(_pages())
    w.crawl(
        f3,
        prog,
        states=["alabama"],
        max_listings=0,
        land=landed.extend,
        save=lambda: None,
    )
    assert f3.calls == []
