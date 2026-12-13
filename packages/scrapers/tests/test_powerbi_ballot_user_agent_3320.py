"""#3320 / #3455: the NCSL Power BI downloader's headless browser says who we are."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src/scrapers/powerbi_ballot_measures/download_powerbi_ballot_measures.py"


def _tree() -> ast.Module:
    return ast.parse(SRC.read_text())


def test_user_agent_names_open_navigator():
    consts = {
        t.id: n.value.value
        for n in _tree().body
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
        for t in n.targets
        if isinstance(t, ast.Name)
    }
    assert "open-navigator" in consts["USER_AGENT"]
    assert "Mozilla" not in consts["USER_AGENT"]


def test_browser_context_uses_the_user_agent():
    calls = [
        n for n in ast.walk(_tree())
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "new_context"
    ]
    assert calls, "no browser context is opened"
    for call in calls:
        kw = {k.arg: k.value for k in call.keywords}
        assert isinstance(kw.get("user_agent"), ast.Name) and kw["user_agent"].id == "USER_AGENT"


def test_parser_reads_each_columns_own_dictionary():
    """A numeric column has no dictionary, so the next column reads D9, not D10 (#3320)."""
    from scrapers.powerbi_ballot_measures.download_powerbi_ballot_measures import parse_dsr

    cols = [{"Name": f"T.c{i}", "Value": f"G{i}"} for i in range(4)]
    payload = {"results": [{"result": {"data": {
        "descriptor": {"Select": cols},
        "dsr": {"DS": [{
            "ValueDicts": {"D0": ["Arizona"], "D1": ["Proposition 319"], "D2": ["Pass", "Fail"]},
            "PH": [{"DM0": [
                {"S": [{"N": "G0", "DN": "D0"}, {"N": "G1", "T": 3}, {"N": "G2", "DN": "D1"}, {"N": "G3", "DN": "D2"}],
                 "C": [0, 0.611, 0, 0]},
            ]}],
        }]},
    }}}]}
    (_, rows), = parse_dsr(payload)
    assert rows == [["Arizona", 0.611, "Proposition 319", "Pass"]]
