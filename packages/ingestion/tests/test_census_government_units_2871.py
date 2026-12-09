"""Census 2022 Government Units reader (#2871): a tiny workbook built in memory."""

from __future__ import annotations

import io
import zipfile
from xml.sax.saxutils import escape

from ingestion.census import government_units as g

_NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
_RNS = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def _col(i: int) -> str:
    return chr(ord("A") + i)


def _sheet_xml(rows: list[list[str | None]], strings: list[str]) -> str:
    out = []
    for ri, row in enumerate(rows, 1):
        cells = []
        for ci, v in enumerate(row):
            if v is None:
                continue
            ref = f"{_col(ci)}{ri}"
            if ri > 1 and ci == 1 and v.startswith("inline:"):  # one inline string cell
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(v[7:])}</t></is></c>')
            else:
                strings.append(v)
                cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
        out.append(f'<row r="{ri}">{"".join(cells)}</row>')
    return f'<worksheet {_NS}><sheetData>{"".join(out)}</sheetData></worksheet>'


def _workbook(sheets: dict[str, list[list[str | None]]]) -> bytes:
    strings: list[str] = []
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        rels, entries = [], []
        for i, (name, rows) in enumerate(sheets.items(), 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", _sheet_xml(rows, strings))
            rels.append(
                f'<Relationship Id="rId{i}" Type="worksheet" Target="worksheets/sheet{i}.xml"/>'
            )
            entries.append(f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>')
        z.writestr("xl/workbook.xml", f'<workbook {_NS} {_RNS}><sheets>{"".join(entries)}</sheets></workbook>')
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(rels) + "</Relationships>",
        )
        sst = "".join(f"<si><t>{escape(s)}</t></si>" for s in strings)
        z.writestr("xl/sharedStrings.xml", f"<sst {_NS}>{sst}</sst>")
    return buf.getvalue()


GENERAL = [
    ["CENSUS_ID_PID6", "CENSUS_ID_GIDID", "UNIT_NAME", "UNIT_TYPE", "TITLE", "STATE",
     "WEB_ADDRESS", "POPULATION", "FIPS_STATE", "FIPS_COUNTY", "FIPS_PLACE", "IS_ACTIVE"],
    ["100001", "01201100100000", "CITY OF EXAMPLE", "2 - MUNICIPAL", "MAYOR", "AL",
     " https://example.al.gov ", "1234", "01", "001", "00100", "Y"],
]
SPECIAL = [
    ["CENSUS_ID_PID6", "CENSUS_ID_GIDID", "UNIT_NAME", "FUNCTION_NAME", "STATE", "WEB_ADDRESS", "IS_ACTIVE"],
    ["200001", "inline:06402400100000", "EXAMPLE FIRE DISTRICT", "24 - LOCAL FIRE PROTECTION", "CA", None, "N"],
    ["251361", None, "NEW AUTHORITY", "24 - LOCAL FIRE PROTECTION", "CA", "https://x.org", "Y"],
    ["", None, "NO ID AT ALL", None, "CA", None, "Y"],
]
SCHOOL = [
    ["CENSUS_ID_PID6", "CENSUS_ID_GIDID", "UNIT_NAME", "ENROLLMENT", "SCHOOL_LEVEL_DESCRIPTION"],
    ["300001", "05505000100000", "EXAMPLE USD", "980", "ELEMENTARY"],
]


def _read(**extra: list[list[str | None]]) -> dict[str, dict]:
    sheets = {"General Purpose": GENERAL, "Special District": SPECIAL, "School District": SCHOOL, **extra}
    return {r["census_gov_id"]: r for r in g.read_workbook(_workbook(sheets))}


def test_reads_every_sheet_and_maps_columns():
    recs = _read()
    city = recs["01201100100000"]
    assert city["sheet"] == "general_purpose"
    assert city["unit_type"] == "2 - MUNICIPAL"
    assert city["contact_title"] == "MAYOR"
    assert city["web_address"] == "https://example.al.gov"  # trimmed
    assert city["fips_place"] == "00100"  # leading zeros kept
    assert city["is_active"] is True
    assert city["source_year"] == 2022
    assert city["function_name"] is None  # column absent on this sheet

    fire = recs["06402400100000"]  # inline-string cell
    assert fire["sheet"] == "special_district"
    assert fire["function_name"] == "24 - LOCAL FIRE PROTECTION"
    assert fire["is_active"] is False

    school = recs["05505000100000"]
    assert (school["enrollment"], school["school_level"]) == ("980", "ELEMENTARY")


def test_unit_without_14_digit_id_is_keyed_by_pid6_and_blank_rows_dropped():
    recs = _read()
    assert recs["pid6_251361"]["unit_name"] == "NEW AUTHORITY"
    assert not any(r["unit_name"] == "NO ID AT ALL" for r in recs.values())
    assert len(recs) == 4


def test_dependent_school_sheet_and_unknown_sheet():
    dep = [["CENSUS_ID_PID6", "CENSUS_ID_GIDID", "UNIT_NAME"], ["400001", "09509000100000", "DEP SCHOOLS"]]
    recs = _read(**{"DEP School Dist": dep, "Notes": [["X"], ["y"]]})
    assert recs["09509000100000"]["sheet"] == "dependent_school_district"
    assert len(recs) == 5


def test_reads_the_zip_that_wraps_the_workbook():
    inner = _workbook({"General Purpose": GENERAL})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Govt_Units_2022_Final.xlsx", inner)
        z.writestr("Documentation.pdf", b"%PDF")
    recs = g.read_workbook(buf.getvalue())
    assert [r["census_gov_id"] for r in recs] == ["01201100100000"]


def test_every_record_has_exactly_the_bronze_columns():
    for r in _read().values():
        assert set(r) == set(g.COLS)
