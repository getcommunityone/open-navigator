"""An open data release can't hold transcript text, personal details, unsourced rows or broken keys (#5964).

Every row here is made up for the tests and lives only in this file.
"""

import csv
import json
import os
import shutil
from pathlib import Path

import pyarrow as pa
import pyarrow.csv
import pyarrow.parquet as pq
import pytest
from hosting.open_data.build_release import BuildError, build
from hosting.open_data.tables import TABLES, arrow_schema
from hosting.open_data.tables import main as tables_main
from hosting.open_data.validate_release import (
    BODY_WORD,
    INNER_PAGE,
    NOT_A_BODY,
    NOT_A_GOVERNMENT_SITE,
    ONE_OFFICE_SITE,
    SCHOOL_INNER_PAGE,
    main,
    sha256,
    validate,
)

PLACE = {
    "jurisdiction_id": "testville_0100001", "ocd_id": "ocd-division/country:us/state:al/place:testville",
    "geoid": "0100001", "fips": "01001", "state_code": "AL", "state": "Alabama",
}  # fmt: skip
CHECKED = {"verified_date": "2026-12-01"}
ACTION = {
    **PLACE, **CHECKED, "governing_body_id": "b1", "outcome": "approved", "meeting_date": "2026-11-03",
    "official_source_url": "https://www.testville.gov/minutes.pdf", "source_type": "minutes",
}  # fmt: skip
ROWS = {
    "us_local_jurisdictions_portals": {
        **PLACE, **CHECKED, "display_name": "Testville", "jurisdiction_type": "city",
        "website_url": "https://www.testville.gov", "agenda_portal_url": "https://testville.legistar.com/Calendar.aspx",
        "platform": "legistar",
    },
    "us_local_governing_bodies": {
        **PLACE, "governing_body_id": "b1", "body_name": "Testville City Council", "body_type": "council",
        "body_group": "governing", "is_primary": "true",
    },
    "us_local_officials_roster": {
        **PLACE, "body_membership_id": "o1", "governing_body_id": "b1", "body_type": "council",
        "member_name": "Pat Example", "role": "council_member", "role_title": "Council Member", "start_date": "2024-01-02",
        "official_source_url": "https://www.testville.gov/council", "email": "council@testville.gov",
        "as_of_date": "2026-12-01",
    },
    "local_action_index_flock_alpr": {
        **ACTION, "alpr_decision_id": "a1", "action_stage": "contract_new", "technology_tag": "license_plate_reader",
        "vendor_tag": "flock_safety", "contract_amount_usd": "1234.50",
    },
    "local_action_index_data_centers": {
        **ACTION, "data_center_decision_id": "a1", "action_stage": "moratorium", "effective_date": "2026-11-03", "expiration_date": "2027-05-03",
    },
    "local_action_index_health": {
        **ACTION, "health_decision_id": "a1", "action_stage": "ordinance", "health_topic": "water_fluoridation",
    },
}  # fmt: skip
ALPR = "local_action_index_flock_alpr"
PLACES, BODIES = "us_local_jurisdictions_portals", "us_local_governing_bodies"
OFFICIALS = "us_local_officials_roster"


def write_source(folder: Path, changes: dict | None = None, names=tuple(ROWS)) -> Path:
    folder.mkdir()
    for name in names:
        row = ROWS[name]
        row = {**row, **(changes or {}).get(name, {})}
        with (folder / f"{name}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, [*TABLES[name].columns, *(set(row) - set(TABLES[name].columns))])
            writer.writeheader()
            writer.writerow(row)
    return folder


@pytest.fixture
def release(tmp_path):
    return build(write_source(tmp_path / "source"), tmp_path / "v2026.12", "v2026.12")


def tamper(release: Path, name: str, change) -> list[str]:
    """Rewrite a built table, as a faulty exporter would, and return the check's errors.

    The manifest is updated too, so what is found is the content and not the checksum."""
    path = next((release / "parquet" / name).glob("*.parquet"))
    data = change(pq.read_table(path, partitioning=None))
    pq.write_table(data, path)
    csv_path = release / "csv" / f"{name}.csv"
    pa.csv.write_csv(data, csv_path)
    manifest = json.loads((release / "manifest.json").read_text())
    for p in (path, csv_path):
        manifest["files"][p.relative_to(release).as_posix()] = sha256(p)
    (release / "manifest.json").write_text(json.dumps(manifest))
    return [f"{f.table}: {f.message}" for f in validate(release) if f.level == "error"]


def put(name: str, **values):
    """A change that sets columns of the only row, past the build's own checks."""

    def change(data: pa.Table) -> pa.Table:
        return pa.Table.from_pylist([{**data.to_pylist()[0], **values}], schema=arrow_schema(TABLES[name]))

    return change


def test_a_good_release_passes(release):
    assert validate(release) == []
    assert main([str(release)]) == 0


def test_codes_keep_their_leading_zero_and_money_is_exact(release):
    row = pq.read_table(release / "parquet" / ALPR, partitioning=None).to_pylist()[0]
    assert (row["fips"], row["geoid"], str(row["contract_amount_usd"])) == ("01001", "0100001", "1234.50")


@pytest.mark.parametrize("column", ["transcript", "caption", "raw_text", "body_text", "Transcript_Clean", "phone"])
def test_a_banned_column_fails(release, column):
    errors = tamper(release, ALPR, lambda d: d.append_column(column, pa.array(["words"])))
    assert any("banned column" in e for e in errors)
    assert main([str(release)]) == 1


def test_a_column_nobody_defined_fails(release):
    assert any("not in the schema" in e for e in tamper(release, ALPR, lambda d: d.append_column("notes", pa.array(["x"]))))


@pytest.mark.parametrize(
    ("name", "values", "says"),
    [
        (PLACES, {"website_url": "https://testvillepolice.gov"}, "one office's page"),
        (PLACES, {"website_url": "https://clerk@testville.gov"}, "one office's page"),
        (PLACES, {"website_url": "https://www.example.gov/towns/testville.htm"}, "an inner page"),
        (BODIES, {"body_name": "County Council"}, "a county's, listed under a city"),
        (BODIES, {"body_name": "City Council Work Session"}, "not a public body's name"),
        (BODIES, {"body_name": "City Attorney"}, "not a public body's name"),
        (ALPR, {"fips": "1001"}, "fips: "),
        (ALPR, {"geoid": "13001"}, "geoid is not in state_code"),
        (PLACES, {"geoid": "5900028"}, "geoid is not in state_code"),
        (ALPR, {"geoid": "0100002"}, "geoid differs from us_local_jurisdictions_portals"),
        (ALPR, {"ocd_id": "place:testville"}, "ocd_id: "),
        ("us_local_jurisdictions_portals", {"geoid": "01001"}, "wrong length"),
        (ALPR, {"official_source_url": "minutes, page 4"}, "official_source_url: "),
        (ALPR, {"official_source_url": "https://www.openpublica.com/m/1"}, "not the government's own record"),
        (ALPR, {"jurisdiction_id": "nowhere_0199999"}, "jurisdiction_id is not in us_local_jurisdictions_portals"),
        (OFFICIALS, {"jurisdiction_id": "nowhere_0199999"}, "jurisdiction_id is not in"),
        ("local_action_index_data_centers", {"jurisdiction_id": "x"}, "jurisdiction_id is not in"),
        ("local_action_index_health", {"jurisdiction_id": "x"}, "jurisdiction_id is not in"),
        (ALPR, {"governing_body_id": "b2"}, "governing_body_id is not in us_local_governing_bodies"),
        (ALPR, {"record_number": "word " * 60}, "over 200 characters"),
        (ALPR, {"outcome": "a win for residents"}, "outcome: "),
        (OFFICIALS, {"email": "pat@gmail.com"}, "not on a government domain"),
        (OFFICIALS, {"role_title": "Member (205) 555-0100"}, "phone number"),
        (OFFICIALS, {"role_title": "High School Student Representative"}, "student or youth"),
        ("us_local_governing_bodies", {"body_name": "Pat Example Questions for Council"}, "video title"),
        ("us_local_jurisdictions_portals", {"website_url": "http://www.city-data.com/city/x.html"}, "not the government's own"),
        (OFFICIALS, {"district": "12 Example Oak Street"}, "street address"),
        ("local_action_index_data_centers", {"action_stage": "denied"}, "must have the same outcome"),
    ],
)
def test_a_bad_value_fails(release, name, values, says):
    assert any(e.startswith(name) and says in e for e in tamper(release, name, put(name, **values)))


def test_an_indian_education_school_keeps_its_federal_number(release):
    school = {"jurisdiction_type": "school_district", "geoid": "5900028"}
    assert not any("geoid is not in state_code" in e or "wrong length" in e for e in tamper(release, PLACES, put(PLACES, **school)))


@pytest.mark.parametrize("column", ["official_source_url", "verified_date"])
def test_a_missing_source_or_date_fails(release, column):
    def blank(data):
        i = data.schema.get_field_index(column)
        return data.set_column(i, pa.field(column, data.schema.field(column).type), pa.nulls(1, data.schema.field(column).type))

    assert any(f"{column}: " in e for e in tamper(release, ALPR, blank))


def test_a_repeated_primary_key_fails(release):
    assert any("alpr_decision_id repeats" in e for e in tamper(release, ALPR, lambda d: pa.concat_tables([d, d])))


def test_two_towns_of_one_state_cannot_share_a_website(release):
    def add_twin(data):
        row = data.to_pylist()[0]
        twin = {**row, "jurisdiction_id": "twin_0100002", "geoid": "0100002", "website_url": "http://testville.gov/"}
        return pa.Table.from_pylist([row, twin], schema=data.schema)

    assert any("two towns of one state" in e for e in tamper(release, PLACES, add_twin))


@pytest.mark.parametrize("name", ["Select Board", "Selectboard", "Committee of the Whole", "Commissioners Court", "Youth Council",
                                  "Office for Equity and Inclusion Advisory Board", "Mass Transit Department Board"])
def test_a_real_body_name_passes(name):
    assert BODY_WORD.search(name) and not NOT_A_BODY.search(name)


def test_the_check_and_the_dbt_models_use_the_same_patterns():
    macros = (Path(__file__).parents[3] / "dbt_project/macros/open_data.sql").read_text()
    for pattern in (ONE_OFFICE_SITE, NOT_A_GOVERNMENT_SITE, INNER_PAGE, SCHOOL_INNER_PAGE):
        assert f"'{pattern.pattern}'" in macros
    for pattern in (BODY_WORD, NOT_A_BODY):
        assert f"'{pattern.pattern}'" in macros.replace("\\y", "\\b")


NO_PORTAL = {PLACES: {"agenda_portal_url": "", "platform": ""}}


def test_a_release_can_hold_only_places_and_bodies(tmp_path):
    source = write_source(tmp_path / "source", NO_PORTAL, names=(PLACES, BODIES))
    out = build(source, tmp_path / "v2026.12", "v2026.12", [BODIES, PLACES])
    findings = validate(out)
    assert [f.level for f in findings] == ["warning"] and "leaves out" in findings[0].message
    assert {p.name for p in (out / "parquet").iterdir()} == {PLACES, BODIES}
    # its pages load nothing that isn't there
    for page in [*(out / "huggingface").iterdir(), *(out / "kaggle").iterdir()]:
        assert "officials_roster" not in page.read_text() and "local_action_index" not in page.read_text(), page.name


def test_the_two_table_card_must_stay_true(tmp_path):
    """It says every place has a website and the portal columns are empty."""
    release = build(write_source(tmp_path / "a", names=(PLACES, BODIES)), tmp_path / "v1", "v2026.12", [PLACES, BODIES])
    errors = [f.message for f in validate(release) if f.level == "error"]
    assert any("agenda_portal_url has values" in e for e in errors)
    assert any("website_url is empty" in e for e in tamper(release, PLACES, put(PLACES, website_url=None)))


def test_a_table_the_manifest_does_not_name_fails(tmp_path):
    """Its columns would never be looked into."""
    release = build(write_source(tmp_path / "a", NO_PORTAL, names=(PLACES, BODIES)), tmp_path / "v1", "v2026.12", [PLACES, BODIES])
    extra = release / "parquet" / OFFICIALS / "x.parquet"
    extra.parent.mkdir()
    pq.write_table(pa.table({"home_address": ["x"]}), extra)
    manifest = json.loads((release / "manifest.json").read_text())
    manifest["files"][extra.relative_to(release).as_posix()] = sha256(extra)
    (release / "manifest.json").write_text(json.dumps(manifest))
    assert any("belongs to no table" in f.message for f in validate(release) if f.level == "error")
    del manifest["tables"]
    (release / "manifest.json").write_text(json.dumps(manifest))
    assert any("doesn't say which tables" in f.message for f in validate(release) if f.level == "error")


@pytest.mark.parametrize("pages", ["github", "places/github"])
def test_the_public_repository_check_builds_its_own_tables(tmp_path, pages):
    """The workflow's command names the tables that repository holds."""
    import yaml

    folder = Path(__file__).parents[1] / "src/hosting/open_data/templates" / pages
    steps = yaml.safe_load((folder / ".github/workflows/check-data.yml").read_text())["jobs"]["check"]["steps"]
    command = steps[-1]["run"].split()
    names = command[command.index("--tables") + 1 :] if "--tables" in command else list(TABLES)
    changes = NO_PORTAL if pages.startswith("places") else None
    assert validate(build(write_source(tmp_path / "a", changes, names=names), tmp_path / "v", "v2000.01", names)) is not None


@pytest.mark.parametrize(("names", "says"), [([BODIES], "needs"), ([PLACES], "no pages"), (["transcripts"], "not a table")])
def test_a_set_of_tables_that_makes_no_sense_is_refused(tmp_path, names, says):
    with pytest.raises(BuildError, match=says):
        build(write_source(tmp_path / "source"), tmp_path / "out", "v2026.12", names)
    assert not (tmp_path / "out").exists()


def test_a_website_cannot_vouch_for_itself(release):
    places = "us_local_jurisdictions_portals"
    tamper(release, places, put(places, website_url="https://sites.google.com/site/testville"))
    warned = [f.message for f in validate(release) if f.level == "warning" and f.table == places]
    assert any("website_url is on a host we don't know" in m for m in warned)


def test_an_unknown_host_is_only_a_warning(release):
    assert tamper(release, ALPR, put(ALPR, official_source_url="https://example.com/x.pdf")) == []
    assert any(f.level == "warning" and "by hand" in f.message for f in validate(release))


def test_a_file_added_or_changed_after_the_build_fails(release):
    (release / "parquet" / "meetings_transcripts.parquet").write_bytes(b"x")
    with (release / "csv" / f"{ALPR}.csv").open("a") as f:
        f.write("\n")
    messages = [f.message for f in validate(release)]
    assert "parquet/meetings_transcripts.parquet is not in the manifest" in messages
    assert f"csv/{ALPR}.csv changed after the manifest was written" in messages


def test_a_bad_source_row_names_its_line_and_writes_nothing(tmp_path):
    source = write_source(tmp_path / "source", {ALPR: {"fips": "1001"}})
    with pytest.raises(BuildError, match=f"{ALPR}.csv row 2: fips"):
        build(source, tmp_path / "out", "v2026.12")
    assert not (tmp_path / "out").exists()


def test_a_source_with_a_transcript_column_is_refused(tmp_path):
    with pytest.raises(BuildError, match="transcript"):
        build(write_source(tmp_path / "source", {ALPR: {"transcript": "x"}}), tmp_path / "out", "v2026.12")


def test_a_published_version_is_never_rebuilt(release, tmp_path):
    with pytest.raises(BuildError, match="already exists"):
        build(tmp_path / "source", release, "v2026.12")


def test_the_card_lists_every_table_and_real_counts(release):
    card = (release / "huggingface" / "README.md").read_text()
    for name in TABLES:
        assert f"config_name: {name}" in card
        assert f"| `{name}` | 1 | 1 | 1 |" in card
    assert "No transcripts" in card and "$" not in card


def test_neutral_line_matches_the_site():
    """The card, the Kaggle page and the data repository say the owner's line word for word (AGENTS.md)."""
    root = Path(__file__).parents[3]
    site = (root / "web_app/src/utils/neutralLine.ts").read_text()
    line = "For information and research only. CommunityOne is a nonprofit and takes no position on"
    assert line in site
    templates = root / "packages/hosting/src/hosting/open_data/templates"
    for name in ("huggingface/README.md", "github/README.md", "kaggle/dataset-metadata.json", "kaggle/starter-notebook.ipynb"):
        assert line in (templates / name).read_text(), name
        assert line in (templates / "places" / name).read_text(), f"places/{name}"


def test_the_released_tables_are_the_dbt_tables():
    """Names, types, keys and labels come from the warehouse schema, never from a second list (#5964)."""
    assert tables_main(["--check", "--schema", str(Path(__file__).parents[3] / "dbt_project/models/marts/_schema_open_data.yml")]) == 0


def test_a_government_with_no_link_fails(release):
    name = "us_local_jurisdictions_portals"
    assert any("at least one link" in e for e in tamper(release, name, put(name, website_url=None, agenda_portal_url=None)))


def test_the_check_runs_from_a_copy_without_the_hosting_package(tmp_path):
    """The public data repository holds a copy of this folder, so it may only import itself."""
    package = Path(__file__).parents[1] / "src/hosting/open_data"
    shutil.copytree(package, tmp_path / "open_data")
    source = write_source(tmp_path / "source")
    import subprocess
    import sys

    env = {**os.environ, "PYTHONPATH": str(tmp_path)}
    command = [sys.executable, "-m", "open_data.build_release", "--source", str(source), "--out", str(tmp_path / "r")]
    assert subprocess.run([*command, "--version", "v2026.12"], check=False, cwd=tmp_path, env=env).returncode == 0
