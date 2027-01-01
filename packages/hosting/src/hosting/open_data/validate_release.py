"""Check an open data release before anyone uploads it (#5964).

    python -m hosting.open_data.validate_release releases/v2026.12

Exit code 0 when the release can be published, 1 when it has an error. Warnings don't stop a release. The checks read
the Parquet and CSV files themselves, not the source rows, so they hold whatever built the release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq
from loguru import logger
from pydantic import ValidationError

from .tables import (
    BODIES,
    JURISDICTIONS,
    MAX_TEXT,
    MAX_URL,
    TABLES,
    VERSION,
    Table,
    arrow_schema,
    pick_tables,
)

# Any column whose name holds one of these is meeting text or a private detail, whatever the rest of the name says.
BANNED_COLUMN_PARTS = (
    "transcript", "caption", "raw_text", "body_text", "full_text", "verbatim", "utterance", "speaker", "excerpt",
    "quote", "home_address", "street_address", "phone", "personal",
)  # fmt: skip

# Sites that describe the record but aren't it. Their pages can lead to a source; they can't be one.
NOT_OFFICIAL_HOSTS = (
    "openpublica.com", "civicsearch.org", "datacentertracker.org", "sitingradar.com", "deflock.org", "deflock.me",
    "wikipedia.org", "reddit.com",
)  # fmt: skip

# Somebody else's page about a place, never its own website: the same list as the dbt macro is_not_a_government_site.
NOT_A_GOVERNMENT_SITE = re.compile(
    r"((^|\.)(akml\.org|hometownlocator\.com|city-data\.com|wikipedia\.org|okhistory\.org|hugook\.com|"
    r"applitrack\.com|dalehollowlake\.org|lawrencecc\.org|bestplaces\.net|skyways\.org|"
    r"westportindianabusinesses\.org)$|chamber\.(com|org|net)$|(chapel|poa|hoa)\.(com|org|net)$|tourism|"
    r"merchants|genweb|^(visit|discover(?!y)|explore(?!r)))"
)

# A page of one office, a payment page or an email address: the same pattern as the dbt macro is_one_office_site.
ONE_OFFICE_SITE = re.compile(
    r"(?:@|^[^/]*(?:police(?!jury)|sheriff|clerk|authority|ncourt|paythatticket|boropres|recycling|gearup)|"
    r"^rpc\.|^[^/]*(?:pd|coso|fire|911)(?:[a-z]{2})?\.(?:gov|org|com|net|us)(?:/|$)|/.*(?:surveyor|sheriff|"
    r"police-dep|onlinepayment))"
)

# An inner page, not a home page: the same patterns as the dbt macro is_inner_page.
INNER_PAGE = re.compile(r"/(?!(?:main|home|wp|index[^/]*|default[^/]*)$)")
SCHOOL_INNER_PAGE = re.compile(r"/(?:page|districts|municipal-services)/")

# A body's name holds one of these words, and none of the marks of a meeting, a staff office or a test entry. Both are the
# patterns of the dbt macro is_public_body_name.
BODY_WORD = re.compile(
    r"\b(?:boards?|selectboards?|councils?|commissions?|commissioners?|committees?|subcommittees?|authority|"
    r"task ?force|assembly|aldermen|trustees|supervisors|selectmen|canvassers|legislature|legislators|court|"
    r"panel|caucus|corporation|agency|(?:work|working|advisory) ?(?:group|body)|workgroup|district|"
    r"organization|(?:hearing|zoning) (?:examiner|master|officer))\b",
    re.IGNORECASE,
)
NOT_A_BODY = re.compile(
    r"(?:do not use|don.?t use|\bold$|\bcancell?ed$|\bonly$|^test\b|\btraining$|testing &|none selected|"
    r"\bcommittee \d+$|- \d+$|^boards or|\bday$|\b20\d\d\b|\bsessions?\b|\bworkshops?\b|\bhearings\b|"
    r"\bretreat\b|\bgathering\b|\bconsultation\b|public comment|\bspecial (?:called )?meeting|\b(?:emergency|"
    r"informal|organizational) meeting|\bhoa\b|^term end|\b(?:office|dept|department|division|director|"
    r"manager|staff|clerk|team|sag)$|^(?!.*(?:board|commission|committee|council)$)(?:(?:office|clerk|"
    r"department|division) |.*/)|^(?:council )?chief of staff|^clerk (?:of|to) |freeholders|"
    r"commissioners zoning$|\bcsc$|^(.+) \1$)",
    re.IGNORECASE,
)

# Anyone can have a page here, so one government's page doesn't make the host official.
SHARED_HOSTS = ("sites.google.com", "facebook.com")

# Meeting vendors a government posts its own records on (AGENTS.md, "Public meeting platforms").
PORTAL_HOSTS = (
    "granicus.com", "legistar.com", "civicclerk.com", "civicplus.com", "iqm2.com", "swagit.com", "civicweb.net",
    "escribemeetings.com", "primegov.com", "boarddocs.com", "boardbook.org", "eboardsolutions.com", "powerdms.com",
    "municodemeetings.com", "cablecast.tv", "novusagenda.com", "suiteonemedia.com", "townhallstreams.com",
    "youtube.com", "youtu.be", "vimeo.com", "boxcast.tv",
)  # fmt: skip

PLACE_COPIES = ("ocd_id", "geoid", "fips", "state_code", "state")
PHONE = re.compile(r"(?<!\d)(?:\(\d{3}\)\s?|\d{3}[-. ])\d{3}[-. ]\d{4}(?!\d)")
STREET = re.compile(
    r"\b\d{1,5}\s+(?:[A-Za-z.]+\s+){1,3}(?:st|street|ave|avenue|rd|road|dr|drive|ln|lane|blvd|boulevard|ct|court)\b",
    re.IGNORECASE,
)
# May be a minor, so never in a release.
STUDENT = re.compile(r"\b(?:student|youth|teen|junior)", re.IGNORECASE)
# Words of a video title about somebody speaking, not of a body's name.
SPEAKER = re.compile(r"\b(?:speaks|questions for|comments (?:at|on|to|for)|addresses|meets)\b", re.IGNORECASE)
GOV_HOST = re.compile(r"(?:\.gov|\.mil|\.[a-z]{2}\.us)$")


@dataclass(frozen=True)
class Finding:
    level: str  # "error" or "warning"
    table: str
    message: str


def bare_url(url: str) -> str:
    """A URL as compared with another, as the dbt macro bare_url writes it."""
    return re.sub(r"^https?://(www\.)?|/+$", "", url.lower())


def host_of(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""


def on_host(host: str, site: str) -> bool:
    return host == site or host.endswith("." + site)


def is_government_host(host: str, own_site: str) -> bool:
    """True for .gov, .mil and state or local .us names, and for the government's own website."""
    return bool(GOV_HOST.search(host)) or bool(own_site and on_host(host, own_site))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _some(keys: list[str]) -> str:
    shown = ", ".join(map(str, keys[:5]))
    return f"{len(keys)} row(s), for example {shown}"


class Release:
    def __init__(self, folder: Path):
        self.folder = folder
        self.findings: list[Finding] = []
        self.frames: dict[str, pd.DataFrame] = {}
        self.tables: list[Table] = list(TABLES.values())  # narrowed to the manifest's "tables" in check_files

    def error(self, table: str, message: str) -> None:
        self.findings.append(Finding("error", table, message))

    def warn(self, table: str, message: str) -> None:
        self.findings.append(Finding("warning", table, message))

    def check(self) -> list[Finding]:
        self.check_files()
        for table in self.tables:
            data = self.read(table)
            if data is None:
                continue
            self.check_columns(table, data)
            self.check_csv(table, data)
            if data.schema.names != table.columns:
                continue  # the row checks need the right columns, and the errors above already say what is wrong
            # object columns keep empty values as None and whole numbers whole
            frame = self.frames[table.name] = pd.DataFrame(data.to_pylist(), columns=table.columns, dtype=object)
            if frame.empty:
                self.warn(table.name, "has no rows")
            self.check_rows(table, frame)
            self.check_text(table, frame)
        for table in self.tables:
            if table.name in self.frames:
                self.check_keys(table, self.frames[table.name])
                self.check_links(table, self.frames[table.name])
        return self.findings

    def check_files(self) -> None:
        """The manifest matches the files, and no file sits in the release that it doesn't list."""
        path = self.folder / "manifest.json"
        if not path.is_file():
            self.error("release", "manifest.json is missing")
            return
        manifest = json.loads(path.read_text())
        if not VERSION.match(str(manifest.get("version", ""))):
            self.error("release", f"version {manifest.get('version')!r} is not like v2026.12")
        named = manifest.get("tables")
        if named is None:
            self.error("release", "the manifest doesn't say which tables are in the release")
            named = list(TABLES)
        try:
            self.tables = pick_tables(named)
        except ValueError as err:
            self.error("release", f"manifest tables: {err}")
        if len(self.tables) < len(TABLES):
            self.warn("release", f"leaves out {', '.join(sorted(TABLES.keys() - {t.name for t in self.tables}))}")
        listed = manifest.get("files", {})
        found = {
            p.relative_to(self.folder).as_posix()
            for kind in ("parquet", "csv")
            for p in (self.folder / kind).rglob("*")
            if p.is_file()
        }
        picked = {t.name for t in self.tables}
        for name in sorted(found):
            # parquet/<table>/<shard> or csv/<table>.csv: a file of any other table would never be looked into
            if name.split("/")[1].removesuffix(".csv") not in picked:
                self.error("release", f"{name} belongs to no table the manifest names")
        for name in sorted(found - listed.keys()):
            self.error("release", f"{name} is not in the manifest")
        for name in sorted(listed.keys() - found):
            self.error("release", f"{name} is in the manifest but not in the release")
        for name in sorted(found & listed.keys()):
            if sha256(self.folder / name) != listed[name]:
                self.error("release", f"{name} changed after the manifest was written")

    def read(self, table: Table) -> pa.Table | None:
        shards = sorted((self.folder / "parquet" / table.name).glob("*.parquet"))
        if not shards:
            self.error(table.name, "has no Parquet file")
            return None
        try:
            # partitioning=None: a folder name must never add a column
            return pa.concat_tables([pq.read_table(s, partitioning=None) for s in shards])
        except pa.ArrowException as err:
            self.error(table.name, f"can't be read: {err}")
            return None

    def check_columns(self, table: Table, data: pa.Table) -> None:
        for name in data.schema.names:
            part = next((p for p in BANNED_COLUMN_PARTS if p in name.lower()), None)
            if part:
                self.error(table.name, f"banned column {name!r} (holds {part!r})")
            elif name not in table.columns:
                self.error(table.name, f"column {name!r} is not in the schema")
        for name in table.columns:
            if name not in data.schema.names:
                self.error(table.name, f"column {name!r} is missing")
        for field in arrow_schema(table):
            if field.name in data.schema.names and data.schema.field(field.name).type != field.type:
                self.error(table.name, f"column {field.name!r} is {data.schema.field(field.name).type}, not {field.type}")

    def check_csv(self, table: Table, data: pa.Table) -> None:
        """The CSV holds the same rows as the Parquet file."""
        path = self.folder / "csv" / f"{table.name}.csv"
        if not path.is_file():
            self.error(table.name, "has no CSV file")
            return
        kinds = {f.name: f.type for f in arrow_schema(table)}
        try:
            text = pacsv.read_csv(
                path, convert_options=pacsv.ConvertOptions(column_types=kinds, null_values=[""], strings_can_be_null=True)
            )
        except pa.ArrowException as err:
            self.error(table.name, f"CSV can't be read: {err}")
            return
        if text.schema.names != data.schema.names or text.to_pylist() != data.to_pylist():
            self.error(table.name, "CSV and Parquet don't hold the same rows")

    def check_rows(self, table: Table, frame: pd.DataFrame) -> None:
        """Formats, required values, allowed labels and dates, from the table's model."""
        wrong: dict[str, list[str]] = defaultdict(list)
        for row in frame.to_dict("records"):
            try:
                table.model.model_validate(row)
            except ValidationError as err:
                for e in err.errors():
                    where = ".".join(map(str, e["loc"])) or "row"
                    wrong[f"{where}: {e['msg']}"].append(row[table.primary_key])
        for message, keys in wrong.items():
            self.error(table.name, f"{message} ({_some(keys)})")

    def check_text(self, table: Table, frame: pd.DataFrame) -> None:
        """No long text, phone numbers or street addresses in any value."""
        for field in arrow_schema(table):
            if field.type != pa.string():
                continue
            values = frame[field.name]
            is_url = field.name.endswith("_url")
            tests = {f"{field.name} is over {MAX_URL if is_url else MAX_TEXT} characters": lambda v, u=is_url: (
                len(v) > (MAX_URL if u else MAX_TEXT)
            )}
            if not is_url and not field.name.endswith("_id"):
                tests[f"{field.name} looks like a phone number"] = lambda v: bool(PHONE.search(v))
                tests[f"{field.name} looks like a street address"] = lambda v: bool(STREET.search(v))
            if field.name in ("role", "role_title"):
                tests[f"{field.name} is a student or youth member"] = lambda v: bool(STUDENT.search(v))
            if field.name == "body_name":
                tests["body_name reads like a video title about a speaker"] = lambda v: bool(SPEAKER.search(v))
                tests["body_name is not a public body's name"] = lambda v: not BODY_WORD.search(v) or bool(NOT_A_BODY.search(v))
            for message, test in tests.items():
                hit = values.map(lambda v, t=test: isinstance(v, str) and t(v)).astype(bool)
                if hit.any():
                    self.error(table.name, f"{message} ({_some(frame.loc[hit, table.primary_key].tolist())})")

    def check_keys(self, table: Table, frame: pd.DataFrame) -> None:
        """Primary keys are unique, foreign keys exist, and copied columns match the row they came from."""
        key = frame[table.primary_key]
        if key.duplicated().any():
            self.error(table.name, f"{table.primary_key} repeats ({_some(key[key.duplicated()].tolist())})")
        for column, (parent_name, parent_key) in table.foreign_keys.items():
            parent = self.frames.get(parent_name)
            if parent is None:
                self.error(table.name, f"{column} can't be checked: {parent_name} has errors")
                continue
            orphan = frame[column].notna() & ~frame[column].isin(set(parent[parent_key]))
            if orphan.any():
                self.error(table.name, f"{column} is not in {parent_name} ({_some(key[orphan].tolist())})")
            copies = ("jurisdiction_id", "body_type") if column == "governing_body_id" else PLACE_COPIES
            lookup = parent.drop_duplicates(parent_key).set_index(parent_key)
            for copy in copies:
                if copy not in frame or copy not in parent:
                    continue
                expected = frame[column].map(lookup[copy])
                known = frame[column].isin(lookup.index)
                same = (frame[copy] == expected) | (frame[copy].isna() & expected.isna())
                if (known & ~same).any():
                    self.error(table.name, f"{copy} differs from {parent_name} ({_some(key[known & ~same].tolist())})")

    def check_links(self, table: Table, frame: pd.DataFrame) -> None:
        """Sources are the government's own, and an email is on a government domain."""
        places = self.frames.get(JURISDICTIONS)
        if table.name == BODIES and places is not None:
            kinds = dict(zip(places["jurisdiction_id"], places["jurisdiction_type"], strict=True))
            county = frame["body_name"].str.contains(r"\bcounty\b", case=False) & ~frame["body_name"].str.contains(r"city[- ]county", case=False)
            county &= frame["jurisdiction_id"].map(kinds).isin(["city", "town", "school_district"])
            if county.any():
                self.error(table.name, f"body_name is a county's, listed under a city ({_some(frame.loc[county, table.primary_key].tolist())})")
        sites = {} if places is None else dict(zip(places["jurisdiction_id"], places["website_url"], strict=True))
        # A "website" that is really a page on a shared host must not make everything on that host official.
        own = {k: host_of(v) for k, v in sites.items() if v}
        own = {k: "" if any(on_host(h, p) for p in PORTAL_HOSTS + SHARED_HOSTS) else h for k, h in own.items()}
        url_columns = [c for c in frame.columns if c.endswith("_url")]
        aggregator, unknown, mail = defaultdict(list), defaultdict(list), []
        if table.name == JURISDICTIONS:
            self.check_websites(table, frame)
        for row in frame.to_dict("records"):
            key, site = row[table.primary_key], own.get(row["jurisdiction_id"], "")
            for column in url_columns:
                host = host_of(row[column] or "")
                if not host:
                    continue
                if any(on_host(host, h) for h in NOT_OFFICIAL_HOSTS) or NOT_A_GOVERNMENT_SITE.search(host):
                    aggregator[column].append(key)
                # a website can't vouch for itself
                elif not is_government_host(host, "" if column == "website_url" else site) and not any(on_host(host, h) for h in PORTAL_HOSTS):
                    unknown[column].append(key)
            email = row.get("email")
            if email and not is_government_host(email.rsplit("@", 1)[-1].lower(), site):
                mail.append(key)
        for column, keys in aggregator.items():
            self.error(table.name, f"{column} is not the government's own record ({_some(keys)})")
        for column, keys in unknown.items():
            self.warn(table.name, f"{column} is on a host we don't know: check it by hand ({_some(keys)})")
        if mail:
            self.error(table.name, f"email is not on a government domain ({_some(mail)})")

    def check_websites(self, table: Table, frame: pd.DataFrame) -> None:
        """A website is the main site of that one government."""
        key, bare = frame[table.primary_key], frame["website_url"].map(bare_url, na_action="ignore")
        office = bare.map(lambda v: isinstance(v, str) and bool(ONE_OFFICE_SITE.search(v))).astype(bool)
        if office.any():
            self.error(table.name, f"website_url is one office's page, not the main site ({_some(key[office].tolist())})")
        inner = pd.Series(
            [
                isinstance(url, str) and bool((SCHOOL_INNER_PAGE if kind == "school_district" else INNER_PAGE).search(url))
                for url, kind in zip(bare, frame["jurisdiction_type"], strict=True)
            ],
            index=frame.index, dtype=bool,
        )  # fmt: skip
        if inner.any():
            self.error(table.name, f"website_url is an inner page, not a home page ({_some(key[inner].tolist())})")
        if {t.name for t in self.tables} == {JURISDICTIONS, BODIES}:
            # the pages of a two-table release say both of these
            if bare.isna().any():
                self.error(table.name, f"website_url is empty, and the card says every place has one ({_some(key[bare.isna()].tolist())})")
            for column in ("agenda_portal_url", "platform", "video_archive_url"):
                if frame[column].notna().any():
                    self.error(table.name, f"{column} has values, and the card says it is empty: change the card first")
        towns = frame["jurisdiction_type"].isin(["city", "town"]) & bare.notna()
        shared = towns & pd.DataFrame({"state": frame["state_code"], "site": bare})[towns].duplicated(keep=False).reindex(frame.index, fill_value=False)
        if shared.any():
            self.error(table.name, f"website_url is given to two towns of one state ({_some(key[shared].tolist())})")


def validate(folder: Path) -> list[Finding]:
    return Release(Path(folder)).check()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check an open data release before it is uploaded.")
    parser.add_argument("release", type=Path, help="release folder, for example releases/v2026.12")
    args = parser.parse_args(argv)
    findings = validate(args.release)
    for f in findings:
        (logger.error if f.level == "error" else logger.warning)("{}: {}", f.table, f.message)
    errors = sum(f.level == "error" for f in findings)
    if errors:
        logger.error("{} error(s): do not publish {}", errors, args.release)
        return 1
    logger.success("{} passed with {} warning(s)", args.release, len(findings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
