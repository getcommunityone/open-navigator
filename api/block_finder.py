"""Which Census blocks an address or a street corner is in, each named by the streets around it (#6107, MAP-5.1).

Everything comes from the U.S. Census Bureau for one answer: the geocoder says where the place is, and its map service gives
the 2020 block outlines and the street lines. Nothing is stored, and no function here logs what it was asked.

A street goes round a block when it runs along the block's outline. The names follow the rule of ``int_census__home_area``: at
least two streets, on at least half of the outline, up to four of them, never an alley or a driveway. A block with less is "along" its
streets. The rule there that a block needs 10 homes is for naming someone else's home; here readers are told about their own.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import httpx

from api.routes.geocode import _USER_AGENT

SERVICE = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb"
BLOCK_LAYER = f"{SERVICE}/tigerWMS_Census2020/MapServer/10/query"
ROADS = f"{SERVICE}/Transportation/MapServer/identify"
#: Primary, secondary and local roads, in one request.
ROAD_LAYERS = "all:2,6,8"
#: The map service answers in half a second or hangs (measured 2027-01-02), so a slow request is dropped and sent again.
TRIES = 3
TRY_SECONDS = 4.0
ROAD_CLASSES = {"S1100", "S1200", "S1400"}
METERS_PER_DEGREE = 111_320
#: A block touches a corner when it is this near it (a wide road has its outline in the middle).
CORNER_METERS = 30
#: A numbered road that also has a name ("State Rte 215" is University Blvd there) goes by its name.
NUMBERED = re.compile(r"^(?:(?:State|US|Co|County|Old|N|S|E|W) )*(?:Hwy|Rte|Rd|Highway|Route) \d+|^(?:I|US|CR|SR)-")
#: Smaller than this is a strip between two lanes, not a block anyone lives on.
SMALLEST_BLOCK_M2 = 1500
ALONG_METERS = 6.0
SAMPLE_METERS = 10.0
#: A rural block can be 200 km round: it is measured at this many points at most, so naming it stays quick.
MOST_SAMPLES = 400
#: How much of the streets is sent for the picture.
PICTURE_METERS = 400
SIDES = ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")

Point = tuple[float, float]  # longitude, latitude; or metres east and north of an origin


@dataclass(frozen=True)
class Block:
    geoid: str
    latitude: float
    longitude: float
    rings: list[list[Point]]  # outer rings


@dataclass(frozen=True)
class Street:
    name: str
    lines: list[list[Point]]


async def _ask(url: str, **params: Any) -> dict[str, Any]:
    for left in reversed(range(TRIES)):
        try:
            async with httpx.AsyncClient(timeout=TRY_SECONDS, headers={"User-Agent": _USER_AGENT}) as client:
                answer = await client.get(url, params={"geometryPrecision": 6, "returnGeometry": "true", **params})
            answer.raise_for_status()
            data = answer.json()
            if data.get("error"):  # the service sends its errors as answers
                raise ValueError("the Census map service did not answer")
            return data
        except httpx.TransportError:
            if not left:
                raise
    raise AssertionError("unreachable")


def _outer_rings(geometry: dict[str, Any] | None) -> list[list[Point]]:
    kind, parts = (geometry or {}).get("type"), (geometry or {}).get("coordinates") or []
    polygons = [parts] if kind == "Polygon" else parts if kind == "MultiPolygon" else []
    return [[(float(p[0]), float(p[1])) for p in polygon[0]] for polygon in polygons if polygon]


def read_blocks(features: Iterable[dict[str, Any]]) -> list[Block]:
    found = []
    for f in features:
        p = f.get("properties") or {}
        if rings := _outer_rings(f.get("geometry")):
            found.append(Block(str(p["GEOID"]), float(p["INTPTLAT"]), float(p["INTPTLON"]), rings))
    return sorted(found, key=lambda b: b.geoid)


def read_streets(results: Iterable[dict[str, Any]]) -> list[Street]:
    by_name: dict[str, list[list[Point]]] = defaultdict(list)
    for r in results:
        p = r.get("attributes") or {}
        name = re.sub(r"^(I|US|CR|SR)- ", r"\1-", " ".join(str(p.get("NAME") or "").split()))
        if name == "Null" or p.get("MTFCC") not in ROAD_CLASSES or not re.search(r"[A-Za-z]{2}|^I-\d", name):
            continue
        if not re.search(r"\b(alley|aly|driveway|drwy)\b", name, re.IGNORECASE):
            paths = (r.get("geometry") or {}).get("paths") or []
            by_name[name].extend([(float(x[0]), float(x[1])) for x in path] for path in paths if len(path) > 1)
    return [Street(name, lines) for name, lines in sorted(by_name.items()) if lines]


def in_meters(points: Iterable[Point], origin: Point) -> list[Point]:
    east = METERS_PER_DEGREE * math.cos(math.radians(origin[1]))
    return [((x - origin[0]) * east, (y - origin[1]) * METERS_PER_DEGREE) for x, y in points]


def _distance(p: Point, a: Point, b: Point) -> float:
    """From a point to a piece of line, in metres."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    long = dx * dx + dy * dy
    t = 0.0 if long == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / long))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _inside(p: Point, ring: Sequence[Point]) -> bool:
    inside = False
    for a, b in pairwise([*ring, ring[0]]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside


def _area(ring: Sequence[Point]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in pairwise([*ring, ring[0]]))) / 2


def _samples(ring: Sequence[Point], step: float) -> list[Point]:
    """Points along an outline, one every ``step`` metres."""
    found, due = [], step / 2
    for a, b in pairwise([*ring, ring[0]]):
        long = math.dist(a, b)
        while due < long:
            found.append((a[0] + (b[0] - a[0]) * due / long, a[1] + (b[1] - a[1]) * due / long))
            due += step
        due -= long
    return found


def _base(name: str) -> str:
    """A street's name without its compass word, so "McFarland Blvd" and "McFarland Blvd E" are one street."""
    return re.sub(r"^(N|S|E|W|NE|NW|SE|SW) (?=\S+ \S)", "", re.sub(r"(\S \S+) (N|S|E|W|NE|NW|SE|SW)$", r"\1", name))


def in_words(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def block_name(block: Block, streets: Sequence[Street]) -> str | None:
    """ "the Census block bounded by 6th St, 7th St, 19th Ave and 20th Ave", "along Main St" when streets are on
    less than half of its outline, or None when no street we can name is beside it."""
    origin = (block.longitude, block.latitude)
    # Each piece of road with the box it can be near, so most are ruled out without measuring.
    pieces = [
        (s.name, a, b, min(a[0], b[0]) - 9, max(a[0], b[0]) + 9, min(a[1], b[1]) - 9, max(a[1], b[1]) + 9)
        for s in streets
        for line in s.lines
        for a, b in pairwise(in_meters(line, origin))
    ]
    rings = [in_meters(ring, origin) for ring in block.rings]
    step = max(SAMPLE_METERS, sum(math.dist(a, b) for r in rings for a, b in pairwise([*r, r[0]])) / MOST_SAMPLES)
    outline = [p for ring in rings for p in _samples(ring, step)]
    if not outline:
        return None
    along: dict[str, int] = defaultdict(int)
    spellings: dict[str, set[str]] = defaultdict(set)
    for p in outline:
        near = [(_distance(p, a, b), name) for name, a, b, w, e, s, n in pieces if w <= p[0] <= e and s <= p[1] <= n]
        if near and (closest := min(near)[0]) <= ALONG_METERS:
            # two names on one line of road: within a metre of each other
            name = min((n for d, n in near if d <= closest + 1), key=lambda n: (bool(NUMBERED.match(n)), n))
            along[_base(name)] += 1
            spellings[_base(name)].add(name)
    round_it = [name for name, n in along.items() if n / len(outline) >= 0.05]
    if not round_it:  # a big block among many short roads: the two longest beside it
        round_it = sorted((name for name, n in along.items() if n / len(outline) >= 0.01), key=lambda name: (-along[name], name))[:2]
    if not round_it:
        return None
    bounded = len(round_it) > 1 and sum(along[name] for name in round_it) / len(outline) >= 0.5
    longest = sorted(round_it, key=lambda name: (-along[name], name))[:4]
    numbered = [(int(m[0]) if (m := re.search(r"\d+", name)) else math.inf, name) for name in longest]
    names = [next(iter(spellings[name])) if len(spellings[name]) == 1 else name for _, name in sorted(numbered)]
    return f"the Census block {'bounded by' if bounded else 'along'} {in_words(names)}"


def sides_of(corner: Point, blocks: Sequence[Block]) -> dict[str, str]:
    """block -> its side of the corner, for the blocks that meet there. Looks 25 and 50 metres out, all the way round."""
    shapes = {b.geoid: [in_meters(r, corner) for r in b.rings] for b in blocks}
    big = {g: rings for g, rings in shapes.items() if sum(map(_area, rings)) >= SMALLEST_BLOCK_M2}
    toward: dict[str, list[Point]] = defaultdict(list)
    for i in range(32):
        way = (math.sin(math.tau * i / 32), math.cos(math.tau * i / 32))
        for out in (25, 50):
            at = (way[0] * out, way[1] * out)
            if hit := next((g for g, rings in big.items() if any(_inside(at, r) for r in rings)), None):
                toward[hit].append(way)
    sides = {}
    for geoid, ways in toward.items():
        bearing = math.degrees(math.atan2(sum(w[0] for w in ways), sum(w[1] for w in ways))) % 360
        sides[geoid] = SIDES[round(bearing / 45) % 8]
    return sides


async def _blocks(**which: Any) -> list[Block]:
    answer = await _ask(BLOCK_LAYER, outFields="GEOID,INTPTLAT,INTPTLON", inSR=4326, outSR=4326, f="geojson", **which)
    return read_blocks(answer.get("features") or [])


async def blocks_at(corner: Point) -> list[Block]:
    return await _blocks(
        geometry=f"{corner[0]},{corner[1]}", geometryType="esriGeometryPoint", distance=CORNER_METERS, units="esriSRUnit_Meter",
        spatialRel="esriSpatialRelIntersects",
    )  # fmt: skip


async def block_by_geoid(geoid: str) -> list[Block]:
    if not re.fullmatch(r"\d{15}", geoid):
        raise ValueError("a Census block is 15 digits")
    return await _blocks(where=f"GEOID='{geoid}'")


async def streets_around(blocks: Sequence[Block]) -> list[Street]:
    points = [p for b in blocks for r in b.rings for p in r]
    if not points:
        return []
    west, east = min(p[0] for p in points) - 0.0005, max(p[0] for p in points) + 0.0005
    south, north = min(p[1] for p in points) - 0.0005, max(p[1] for p in points) + 0.0005
    box = f"{west},{south},{east},{north}"
    answer = await _ask(
        ROADS, geometry=box, geometryType="esriGeometryEnvelope", mapExtent=box, imageDisplay="800,800,96", tolerance=0, sr=4326,
        layers=ROAD_LAYERS, f="json",
    )  # fmt: skip
    return read_streets(answer.get("results") or [])


def near_pieces(streets: Iterable[Street], centre: Point, meters: float = PICTURE_METERS) -> list[Street]:
    """The parts of the streets a picture around ``centre`` can show."""
    found = []
    for s in streets:
        lines = []
        for line in s.lines:
            at, run = in_meters(line, centre), []
            for i, (a, b) in enumerate(pairwise(at)):
                if _distance((0, 0), a, b) <= meters:
                    run = run or [line[i]]
                    run.append(line[i + 1])
                elif run:
                    lines.append(run)
                    run = []
            if run:
                lines.append(run)
        if lines:
            found.append(Street(s.name, lines))
    return found
