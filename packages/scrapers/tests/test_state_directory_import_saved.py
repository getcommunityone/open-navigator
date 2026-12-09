"""#2555: a page saved in the owner's browser joins the crawl cache."""

import pytest
from scrapers.state_directories.crawl import load_index, url_key
from scrapers.state_directories.import_saved import import_saved

URL = "https://www.tn.gov/directory/county-city-web-sites.html"


def test_import_files_page_and_index(tmp_path):
    saved = tmp_path / "saved.html"
    saved.write_text('<html><a href="https://www.knoxvilletn.gov/">Knoxville</a></html>')
    dest = import_saved("tn", URL, saved, cache_dir=tmp_path / "cache")
    assert dest == tmp_path / "cache" / "TN" / f"{url_key(URL)}.html"
    assert "knoxvilletn.gov" in dest.read_text()
    rec = load_index(tmp_path / "cache" / "TN")[URL]
    assert rec["status"] == 200 and rec["source"] == "saved_by_owner"


def test_refuses_bot_check_page(tmp_path):
    saved = tmp_path / "saved.html"
    saved.write_text("<html><title>Just a moment...</title></html>")
    with pytest.raises(ValueError, match="bot-check"):
        import_saved("TN", URL, saved, cache_dir=tmp_path / "cache")


def test_refuses_bad_state_or_url(tmp_path):
    saved = tmp_path / "saved.html"
    saved.write_text("<html></html>")
    with pytest.raises(ValueError):
        import_saved("Tennessee", URL, saved, cache_dir=tmp_path)
    with pytest.raises(ValueError):
        import_saved("TN", "file:///x.html", saved, cache_dir=tmp_path)


def test_nh_pdf_rows_become_matchable_links():
    from scrapers.state_directories.nh_officials_pdf import as_html
    from scrapers.state_directories.parse import extract_links

    page = as_html({"Bath": "http://www.bath-nh.org/", "New Boston": "https://www.newbostonnh.gov/"})
    links = {(lk.text, lk.url) for lk in extract_links(page, "https://mm.nh.gov/x.pdf")}
    assert ("Bath", "http://www.bath-nh.org/") in links


def test_ne_pdf_row_pattern():
    from scrapers.state_directories.ne_cities_pdf import ROW

    line = "O’Neill ......Holt ......401 E. Fremont, 68763-1897 ......(402) 336-3640 ......www.cityofoneill.com"
    m = ROW.match(line)
    assert m and m.group(1) == "O’Neill" and m.group(2) == "www.cityofoneill.com"
