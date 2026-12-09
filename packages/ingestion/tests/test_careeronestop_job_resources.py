"""#2709: the American Job Center file parser (a tiny generated workbook, no downloads)."""

import zipfile

from ingestion.careeronestop.job_resources import (
    file_date,
    parse_records,
    read_xlsx_rows,
)

SHEET = (
    '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
    '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c></row>'
    '<row r="2"><c r="A2"><v>44089</v></c><c r="B2" t="s"><v>3</v></c><c r="C2" t="s"><v>4</v></c></row>'
    '<row r="3"><c r="A3"><v>5</v></c><c r="C3" t="s"><v>4</v></c></row>'
    "</sheetData></worksheet>"
)
STRINGS = ["ID", "Name of Center", "City", "Anchorage Job Center", "Anchorage"]


def _book(path):
    sst = "".join(f"<si><t>{s}</t></si>" for s in STRINGS)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{sst}</sst>',
        )
        z.writestr("xl/worksheets/sheet1.xml", SHEET)
        z.writestr(
            "docProps/core.xml",
            "<cp><dcterms:modified>2026-06-30T10:00:00Z</dcterms:modified></cp>",
        )
    return path


def test_rows_read_with_numbers_and_shared_strings(tmp_path):
    rows = read_xlsx_rows(_book(tmp_path / "a.xlsx"))
    assert rows[0] == {0: "ID", 1: "Name of Center", 2: "City"}
    assert rows[1][0] == "44089"


def test_records_keep_header_names_and_skip_unnamed_rows(tmp_path):
    p = _book(tmp_path / "a.xlsx")
    assert parse_records(p) == [
        (
            "44089",
            {
                "ID": "44089",
                "Name of Center": "Anchorage Job Center",
                "City": "Anchorage",
            },
        )
    ]
    assert str(file_date(p)) == "2026-06-30"
