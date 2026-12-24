"""Census 2020 block point loader (#2928): file parsing only, no network or DB."""

from __future__ import annotations

import zipfile

import pytest

from ingestion.census import block_points as bp


def _line(sumlev: str, geocode: str, lat: str = "+39.7000000", lon: str = "-104.9000000", fields: int = 97) -> str:
    f = [""] * fields
    f[2], f[9], f[92], f[93] = sumlev, geocode, lat, lon
    return "|".join(f) + "\n"


def test_keeps_blocks_only():
    lines = [_line("040", "08"), _line("750", "080010078011000"), _line("740", "080010078011")]
    assert list(bp.parse_geo_header(lines)) == [("080010078011000", 39.7, -104.9)]


def test_a_changed_layout_stops_the_load():
    with pytest.raises(ValueError, match="layout"):
        list(bp.parse_geo_header([_line("750", "080010078011000", fields=98)]))


def test_reads_the_state_zip_with_non_ascii_names(tmp_path):
    path = tmp_path / "co2020.pl.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("cogeo2020.pl", ("Cañon City|x\n" + _line("750", "080010078011000")).encode("latin-1"))
    assert bp.read_state(path, "CO") == [("080010078011000", 39.7, -104.9)]


def test_source_url_names_the_state_folder():
    assert bp.source_url("TX").endswith("/Texas/tx2020.pl.zip")
