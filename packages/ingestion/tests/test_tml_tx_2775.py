"""Texas Municipal League directory grid parsing (#2775). No network."""

from ingestion.leagueofcities.tml_tx import (
    form_fields,
    next_button,
    parse_rows,
    total_pages,
)

PAGE = """
<input type="hidden" name="__VIEWSTATE" id="__VIEWSTATE" value="abc&amp;1" />
<input type="text" name="ctl01$Search$TextBox1" value="" />
<input type="submit" name="ctl01$Grid1$ctl00$ctl03$ctl01$ctl30" value=" " title="Next Page" class="rgPageNext" />
<div>21081</strong> items in <strong>43</strong> pages</div>
<table>
<tr class="rgRow" id="r0"> <td>Council Member</td><td>Daniel Aaron</td><td><a title="City of Waller"
 href="/Online/Directories/TML_Directory_Profile_Display.aspx?ID=130803">City of Waller</a></td><td style="display:none;">130803</td></tr>
<tr class="rgAltRow" id="r1"> <td>Mayor Pro Tem</td><td>DeLane Abbott</td><td><a title="Town of Strawn"
 href="/Online/Directories/TML_Directory_Profile_Display.aspx?ID=79096">Town of Strawn</a></td><td style="display:none;">79096</td></tr>
</table>
"""


def test_parse_rows():
    assert parse_rows(PAGE) == [
        {
            "title": "Council Member",
            "full_name": "Daniel Aaron",
            "municipality_name": "City of Waller",
            "profile_id": "130803",
        },
        {
            "title": "Mayor Pro Tem",
            "full_name": "DeLane Abbott",
            "municipality_name": "Town of Strawn",
            "profile_id": "79096",
        },
    ]


def test_pager():
    assert total_pages(PAGE) == 43
    assert next_button(PAGE) == "ctl01$Grid1$ctl00$ctl03$ctl01$ctl30"
    assert next_button("<p>last page</p>") is None


def test_form_fields_keep_hidden_and_text_only():
    f = form_fields(PAGE)
    assert f["__VIEWSTATE"] == "abc&1"
    assert f["ctl01$Search$TextBox1"] == ""
    assert (
        "ctl01$Grid1$ctl00$ctl03$ctl01$ctl30" not in f
    )  # the submit button is added only when paging
