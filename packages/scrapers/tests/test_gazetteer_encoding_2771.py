"""Census gazetteer files are UTF-8: accents must survive the download (#2771)."""

from scrapers.census.download_census_gazetteer import read_gazetteer_txt


def test_utf8_gazetteer_keeps_accents(tmp_path):
    p = tmp_path / "g.txt"
    p.write_bytes("GEOID\tNAME\n7201\tBayamón\n7202\tMayagüez\n".encode("utf-8"))
    df = read_gazetteer_txt(p)
    assert list(df["NAME"]) == ["Bayamón", "Mayagüez"]
    assert not df["NAME"].str.contains("Ã|Â").any()


def test_latin1_file_still_reads(tmp_path):
    p = tmp_path / "g.txt"
    p.write_bytes("GEOID\tNAME\n7201\tBayamón\n".encode("latin-1"))
    assert list(read_gazetteer_txt(p)["NAME"]) == ["Bayamón"]
