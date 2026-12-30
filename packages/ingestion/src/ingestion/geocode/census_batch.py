"""US Census Bureau batch geocoder client (free, no API key).

Endpoints:
    * ``https://geocoding.geo.census.gov/geocoder/locations/addressbatch``
      (default, ``benchmark=Public_AR_Current``, ``returntype=locations``):
      8 CSV columns per matched row.
    * ``https://geocoding.geo.census.gov/geocoder/geographies/addressbatch``
      (``include_geographies=True``, ``vintage=Current_Current``,
      ``returntype=geographies``): adds state (2d), county (3d), tract (6d),
      and block (4d) FIPS columns -> 15-digit 2020 Census ``block_geoid``.
    * ``https://geocoding.geo.census.gov/geocoder/geographies/coordinates``
      (``lookup_census_block``): resolves a ``(lat, lon)`` pair to its
      15-digit 2020 Census ``block_geoid``.

Returned CSV columns (no header):
    id, input_address, match_status, match_type, matched_address,
    "longitude,latitude", tigerline_id, side[, state_fips, county_fips, tract, block]

Note the coordinate field is ``lon,lat`` (longitude FIRST), which we split into
separate floats. ``match_status`` is ``Match`` / ``No_Match`` / ``Tie``.
"""

from __future__ import annotations

import csv
import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass

from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger

CENSUS_BATCH_URL = (
    "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"
)
CENSUS_GEOGRAPHIES_BATCH_URL = (
    "https://geocoding.geo.census.gov/geocoder/geographies/addressbatch"
)
CENSUS_POINT_URL = (
    "https://geocoding.geo.census.gov/geocoder/geographies/coordinates"
)
BENCHMARK = "Public_AR_Current"
VINTAGE = "Current_Current"
#: 2020 blocks under their 2020 county codes, as the 2020 block files have them (Connecticut has new county codes since).
VINTAGE_2020 = "Census2020_Current"
RETURNTYPE = "locations"
RETURNTYPE_GEOGRAPHIES = "geographies"
BLOCKS_LAYER = "2020 Census Blocks"
# Census documents a 10,000-record-per-request ceiling.
MAX_BATCH = 10_000
_BLOCK_GEOID_RE = re.compile(r"^[0-9]{15}$")


@dataclass(frozen=True)
class CensusGeocodeResult:
    """One parsed result row from the Census batch geocoder."""

    record_id: str
    matched: bool
    latitude: float | None
    longitude: float | None
    matched_address: str | None
    block_geoid: str | None = None


@dataclass(frozen=True)
class CensusAddress:
    """One input address keyed by an opaque record id."""

    record_id: str
    street: str
    city: str = ""
    state: str = ""
    zip_code: str = ""


def build_census_csv(addresses: list[CensusAddress]) -> str:
    """Serialize addresses to the headerless ``id,street,city,state,zip`` CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    for addr in addresses:
        writer.writerow(
            [
                addr.record_id,
                addr.street,
                addr.city,
                addr.state,
                addr.zip_code,
            ]
        )
    return buf.getvalue()


def _parse_coord(raw: str) -> tuple[float | None, float | None]:
    """Parse the Census ``lon,lat`` coordinate field into ``(lat, lon)``."""
    raw = (raw or "").strip()
    if "," not in raw:
        return None, None
    lon_s, lat_s = raw.split(",", 1)
    try:
        return float(lat_s), float(lon_s)
    except ValueError:
        return None, None


def _parse_block_geoid(row: list[str]) -> str | None:
    """Build the 15-digit 2020 Census block GEOID from columns 8..11 of a geographies row."""
    if len(row) < 12:
        return None
    parts = [
        (row[8] or "").strip(),
        (row[9] or "").strip(),
        (row[10] or "").strip(),
        (row[11] or "").strip(),
    ]
    if tuple(len(p) for p in parts) != (2, 3, 6, 4):
        return None
    geoid = "".join(parts)
    return geoid if _BLOCK_GEOID_RE.match(geoid) else None


def parse_census_csv(body: str) -> list[CensusGeocodeResult]:
    """Parse the Census batch-geocoder response CSV into result rows.

    Handles both 8-column ``/locations/addressbatch`` and 12-column
    ``/geographies/addressbatch`` responses, and is resilient to quoting and
    the variable column count of ``No_Match`` rows.
    """
    results: list[CensusGeocodeResult] = []
    reader = csv.reader(io.StringIO(body))
    for row in reader:
        if not row:
            continue
        record_id = (row[0] or "").strip()
        if not record_id:
            continue
        status = (row[2].strip() if len(row) > 2 else "").lower()
        matched = status == "match"
        lat: float | None = None
        lon: float | None = None
        matched_address: str | None = None
        block_geoid: str | None = None
        if matched and len(row) >= 6:
            matched_address = (row[4] or "").strip() or None
            lat, lon = _parse_coord(row[5])
            if lat is None or lon is None:
                matched = False
            else:
                block_geoid = _parse_block_geoid(row)
        results.append(
            CensusGeocodeResult(
                record_id=record_id,
                matched=matched,
                latitude=lat,
                longitude=lon,
                matched_address=matched_address,
                block_geoid=block_geoid,
            )
        )
    return results


def lookup_census_block(
    latitude: float,
    longitude: float,
    *,
    url: str = CENSUS_POINT_URL,
    timeout: float = 20.0,
) -> str | None:
    """Resolve a ``(latitude, longitude)`` point to its 15-digit 2020 Census block GEOID."""
    query = urllib.parse.urlencode(
        {
            "x": f"{longitude:.7f}",
            "y": f"{latitude:.7f}",
            "benchmark": BENCHMARK,
            "vintage": VINTAGE,
            "layers": BLOCKS_LAYER,
            "format": "json",
        }
    )
    req = urllib.request.Request(
        f"{url}?{query}",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    geos = ((payload or {}).get("result") or {}).get("geographies") or {}
    blocks = geos.get(BLOCKS_LAYER) or []
    for item in blocks:
        if isinstance(item, dict):
            geoid = str(item.get("GEOID") or "").strip()
            if _BLOCK_GEOID_RE.match(geoid):
                return geoid
    return None


class CensusBatchGeocoder:
    """Thin client over the Census batch addressbatch endpoint."""

    def __init__(
        self,
        *,
        url: str | None = None,
        timeout: float = 180.0,
        max_batch: int = MAX_BATCH,
        include_geographies: bool = False,
        vintage: str = VINTAGE,
    ) -> None:
        self.include_geographies = include_geographies
        self.vintage = vintage
        self.url = url or (
            CENSUS_GEOGRAPHIES_BATCH_URL if include_geographies else CENSUS_BATCH_URL
        )
        self.timeout = timeout
        self.max_batch = max_batch

    def geocode_batch(
        self, addresses: list[CensusAddress]
    ) -> list[CensusGeocodeResult]:
        """Geocode up to ``max_batch`` addresses in a single POST."""
        if not addresses:
            return []
        if len(addresses) > self.max_batch:
            raise ValueError(
                f"Census batch limited to {self.max_batch}; got {len(addresses)}"
            )
        csv_body = build_census_csv(addresses)
        body, content_type = _multipart_encode(
            csv_body, include_geographies=self.include_geographies, vintage=self.vintage
        )
        req = urllib.request.Request(
            self.url,
            data=body,
            headers={"Content-Type": content_type, "User-Agent": USER_AGENT},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                text = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError:  # the service answered: never retried
            raise
        except (urllib.error.URLError, ConnectionError, TimeoutError) as err:
            text = self._post_outside_vpn(body, content_type, err)
        return parse_census_csv(text)

    def _post_outside_vpn(self, body: bytes, content_type: str, err: Exception) -> str:
        """One retry over the home line when the VPN cuts the connection (owner's rule for government sites, #2014)."""
        import httpx
        from scrapers.net.direct import direct_interface, direct_transport

        iface = direct_interface()
        if iface is None:
            raise err
        logger.info("Census: connection failed ({}); one retry outside the VPN", type(err).__name__)
        with httpx.Client(transport=direct_transport(iface), timeout=self.timeout) as client:
            try:
                response = client.post(self.url, content=body, headers={"Content-Type": content_type, "User-Agent": USER_AGENT})
                response.raise_for_status()
            except httpx.HTTPError:
                raise err from None
        return response.text


def _multipart_encode(
    csv_body: str, *, include_geographies: bool = False, vintage: str = VINTAGE
) -> tuple[bytes, str]:
    """Encode the addressbatch multipart/form-data body (stdlib only)."""
    boundary = uuid.uuid4().hex
    crlf = "\r\n"
    parts: list[str] = []
    parts.append(f"--{boundary}")
    parts.append(
        'Content-Disposition: form-data; name="addressFile"; '
        'filename="addresses.csv"'
    )
    parts.append("Content-Type: text/csv")
    parts.append("")
    parts.append(csv_body)
    fields: tuple[tuple[str, str], ...] = (
        (("benchmark", BENCHMARK), ("vintage", vintage), ("returntype", RETURNTYPE_GEOGRAPHIES))
        if include_geographies
        else (("benchmark", BENCHMARK), ("returntype", RETURNTYPE))
    )
    for field, value in fields:
        parts.append(f"--{boundary}")
        parts.append(f'Content-Disposition: form-data; name="{field}"')
        parts.append("")
        parts.append(value)
    parts.append(f"--{boundary}--")
    parts.append("")
    return crlf.join(parts).encode("utf-8"), (
        f"multipart/form-data; boundary={boundary}"
    )
