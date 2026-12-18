"""Make the story pictures: one photo-quality picture per subject, drawn by a Gemini image model (#4369).

Each name in ``web_app/src/utils/storyPictures.ts`` (``STORY_PICTURES``) has a scene here. A picture is never of a real
place or person, so the page that shows it says it was made with AI. The rules and how to add one:
``web_docs/docs/development/story-pictures.md``.

    LLM_BUDGET_USD_STORY_PICTURES=4 python -m llm.gemini.story_pictures --out web_app/public/story-photos \\
        --originals data/cache/story_pictures/gemini --only city-hall

This is a paid call on a billed key (image models have no free tier). It needs the owner's yes, the step's budget in the
environment, and it stops before ``--max-usd``. A picture already in ``--originals`` is not bought again: delete the
file to redo it.
"""

from __future__ import annotations

import argparse
import base64
import io
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
from loguru import logger

from llm.gemini.keys import KeyRef, available_keys
from llm.usage.budget import require_budget
from llm.usage.calls import LLMCallUsage, record_llm_call

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.1-flash-image"
STAGE = "story-pictures"
#: One 1K picture is $0.067 (aistudio.google.com/docs/pricing, 2026-12-17). The reply also holds about 350 text tokens,
#: which prices.yaml counts at the picture rate, so a picture is logged at about $0.09.
USD_PER_PICTURE = 0.09
#: Widths written for each picture: the card, and the small tile.
WIDTHS = {"": 1344, "-400": 400}
#: A picture whose average brightness (0 to 255) is below this is lifted to it, and one above it is left as it is (#4384).
TARGET_BRIGHTNESS = 100
#: The strongest lift: past this a night scene turns grey.
STRONGEST_LIFT = 0.6

PROMPT_VERSION = "2"
STYLE = (
    "Editorial news photograph, photorealistic, shot on a full-frame camera with a 35mm lens, rich natural colour, fine "
    "detail, wide 16:9 frame. Soft evening or early morning light, well exposed, with clear detail across the whole frame "
    "and deep but open shadows. The main subject sits in the centre and upper right, and the foreground at the lower left is "
    "simple and a little darker, as part of the same scene, never a blank wall. Correct real-world geometry. An ordinary "
    "small American town. No people. No readable words, letters or numbers anywhere: signs, labels and screens are blank or "
    "out of focus. No logos, brands, flags, seals, religious symbols or political symbols. Not a recognisable building or "
    "landmark."
)

SCENES: dict[str, str] = {
    "airports": "A small regional airport apron at dusk, one plain white propeller plane, a low terminal with lit windows.",
    "animals": "A calm mixed-breed dog looking out from a clean animal shelter kennel, warm light.",
    "arts": "A large abstract colourful mural on the side of a brick building downtown at dusk, lit from below.",
    "bars-and-restaurants": "The inside of a welcoming neighbourhood bar in the evening: glowing amber pendant lamps, a long polished wooden "
    "counter with stools, backlit shelves of plain unlabelled bottles, hanging glasses and beer taps.",
    "bike-lanes": "A green-painted protected bike lane beside a tree-lined street at first light, one bicycle locked to a rack.",
    "budget-and-taxes": "A dark wooden desk at night under a lamp: a calculator with a blank display, stacked coins, a pen and "
    "papers too blurred to read.",
    "buses": "A modern city bus waiting at a stop at dusk on a wet street, its destination sign blank, lit windows.",
    "chickens": "Three brown hens in a grassy backyard beside a small wooden coop, golden evening light.",
    "city-hall": "A modest brick small-town city hall with white columns and lit windows at dusk, trees and an empty lawn.",
    "construction": "A building site at sunrise: a steel frame, a crane, scaffolding and stacked timber.",
    "data-centers": "The outside of a modern, clean and well kept data center at dusk: a long low white and grey building, tidy rows of "
    "rooftop cooling units, a mown lawn and a transmission line behind.",
    "events": "An empty street set up for an evening festival: strings of warm lights, striped tents and market stalls.",
    "fire-and-ambulance": "A plain red fire engine parked in an open fire station bay at dusk, hoses and helmets on the wall.",
    "gas-stations": "An unbranded gas station at dusk, a lit plain white canopy over four pumps, an empty forecourt.",
    "health-care": "An empty bright clinic examination room with an exam table, a stool and a stethoscope on the counter.",
    "housing": "A residential street at dusk with a mix of modest houses, duplexes and a small apartment building, warm windows.",
    "laws": "Shelves of old leather-bound books with blank spines and a wooden table in a quiet law library, lamplight.",
    "libraries": "The inside of a public library in the evening: long shelves, a reading table and green lamps.",
    "nature": "A shallow creek running through a green hardwood forest, soft morning mist.",
    "parking": "A half-empty downtown parking lot at dusk, painted bays, lamp posts just coming on.",
    "parks": "A public park at golden hour: a curving path, benches, big trees and a small playground behind.",
    "public-meeting": "An empty town council chamber: a curved wooden dais with microphones and high-backed chairs, rows of seats, "
    "warm wood panelling, a blank wall.",
    "public-safety": "A plain unmarked dark patrol car with an unlit light bar parked on a quiet main street at dawn.",
    "recycling-and-trash": "Blue and green wheeled bins lined up at the curb of a residential street in early morning light.",
    "roundabouts": "An aerial view of a landscaped traffic roundabout with a few cars at dusk, curving roads and trees.",
    "schools": "An empty classroom in late afternoon light: rows of wooden desks, a clean blank board, tall windows.",
    "shelters": "A clean community shelter room at night: a row of neatly made beds with folded blankets, a warm lamp.",
    "shops-and-business": "A row of small-town main street shopfronts at dusk with blank signs, lit windows and awnings.",
    "solar-and-energy": "Rows of solar panels in a field at sunset with a transmission tower in the distance.",
    "sports-fields": "An empty community ball field under floodlights at dusk, freshly cut grass and a chain-link backstop.",
    "street-cameras": "A traffic camera on a metal pole above a quiet intersection at dusk, soft tail-light streaks below.",
    "streets-and-traffic": "A small downtown intersection at dusk seen from the corner: a white ladder crosswalk running straight across "
    "the street, traffic signals and wet pavement.",
    "swimming-pools": "An empty outdoor public swimming pool with lane ropes at dusk, underwater lights on, lounge chairs.",
    "water-and-sewer": "Round clarifier tanks at a water treatment plant at dusk, railings and still water reflecting the sky.",
    "zoning-and-land-use": "An aerial view at golden hour of the edge of a small town, where new houses and streets meet open farmland.",
}


def prompt_for(name: str) -> str:
    return f"{SCENES[name]} {STYLE}"


def request_body(name: str) -> dict[str, Any]:
    return {
        "model": MODEL,
        "input": prompt_for(name),
        "response_format": {
            "type": "image",
            "mime_type": "image/jpeg",
            "aspect_ratio": "16:9",
            "image_size": "1K",
        },
    }


def _images(node: Any) -> Iterator[str]:
    """Every base64 image in a reply, wherever the API puts it."""
    if isinstance(node, dict):
        if node.get("type") == "image" and isinstance(node.get("data"), str):
            yield node["data"]
        else:
            for value in node.values():
                yield from _images(value)
    elif isinstance(node, list):
        for value in node:
            yield from _images(value)


def generate(name: str, key: KeyRef, *, post: Any = httpx.post) -> bytes:
    """Buy one picture and log what it cost. Raises when the reply holds no picture."""
    started = time.monotonic()
    resp = post(
        URL,
        headers={"x-goog-api-key": key.value, "Api-Revision": "2026-05-20"},
        json=request_body(name),
        timeout=180,
    )
    labels = {"stage": STAGE, "api_key_name": key.name, "api_key_tier": key.tier}
    if resp.status_code != 200:
        record_llm_call(
            provider="gemini",
            model=MODEL,
            usage=None,
            is_ok=False,
            error_type=f"http_{resp.status_code}",
            **labels,
        )
        resp.raise_for_status()
    reply = resp.json()
    used = reply.get("usage") or {}
    record_llm_call(
        provider="gemini",
        model=MODEL,
        usage=LLMCallUsage(
            input_token_count=used.get("total_input_tokens"),
            output_token_count=used.get("total_output_tokens"),
            thinking_token_count=used.get("total_thought_tokens"),
            latency_seconds=time.monotonic() - started,
        ),
        is_ok=True,
        **labels,
    )
    data = next(_images(reply), None)
    if data is None:
        raise ValueError(
            f"{name}: the reply holds no picture (status {reply.get('status')})"
        )
    return base64.b64decode(data)


def _lift(rgb: Any) -> Any:
    """Raise the midtones of a dark picture. Black and white stay where they are, so lamps don't burn out."""
    from PIL import ImageStat

    def at(gamma: float) -> Any:
        return rgb.point([round(255 * (v / 255) ** gamma) for v in range(256)] * 3)

    def brightness(im: Any) -> float:
        return ImageStat.Stat(im.convert("L")).mean[0]

    if brightness(rgb) >= TARGET_BRIGHTNESS:
        return rgb
    low, high = STRONGEST_LIFT, 1.0
    if brightness(at(low)) <= TARGET_BRIGHTNESS:
        return at(low)
    for _ in range(8):
        mid = (low + high) / 2
        low, high = (
            (mid, high) if brightness(at(mid)) > TARGET_BRIGHTNESS else (low, mid)
        )
    return at(low)


def write_webp(original: bytes, name: str, out: Path) -> None:
    from PIL import Image

    with Image.open(io.BytesIO(original)) as im:
        rgb = im.convert("RGB")
        # Exactly 16:9, from the middle.
        height = round(rgb.width * 9 / 16)
        if height < rgb.height:
            top = (rgb.height - height) // 2
            rgb = rgb.crop((0, top, rgb.width, top + height))
        rgb = _lift(rgb)
        for suffix, width in WIDTHS.items():
            size = (min(width, rgb.width), round(min(width, rgb.width) * 9 / 16))
            rgb.resize(size, Image.Resampling.LANCZOS).save(
                out / f"{name}{suffix}.webp", "WEBP", quality=78, method=6
            )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--out", type=Path, required=True, help="folder for the .webp files"
    )
    ap.add_argument(
        "--originals",
        type=Path,
        required=True,
        help="folder that keeps each bought picture",
    )
    ap.add_argument(
        "--only", nargs="+", choices=sorted(SCENES), help="just these pictures"
    )
    ap.add_argument(
        "--max-usd", type=float, default=4.0, help="stop before this run costs more"
    )
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    args.originals.mkdir(parents=True, exist_ok=True)

    bought = drops = 0
    keys = [k for k in available_keys() if k.tier == "paid"]
    names = args.only or sorted(SCENES)
    missing = sum(not (args.originals / f"{n}.jpg").exists() for n in names)
    if missing:
        # Once for the run, at its whole cost: each check reads the month's log, which takes most of a minute.
        require_budget(
            model=MODEL,
            stage=STAGE,
            estimate_usd=min(missing * USD_PER_PICTURE, args.max_usd),
        )
    for name in names:
        original = args.originals / f"{name}.jpg"
        if not original.exists():
            if (bought + 1) * USD_PER_PICTURE > args.max_usd:
                logger.warning(
                    "stopped at {} pictures: the next one would pass ${}",
                    bought,
                    args.max_usd,
                )
                return 3
            while keys:
                try:
                    original.write_bytes(generate(name, keys[0]))
                    break
                except httpx.HTTPStatusError as err:
                    if err.response.status_code not in (402, 403, 429):
                        raise
                    logger.warning(
                        "{} refused ({}): trying the next key",
                        keys[0].name,
                        err.response.status_code,
                    )
                    keys.pop(0)
                except httpx.TransportError as err:
                    # The picture may still have been billed, so it counts towards the cap. One more try, then stop.
                    bought += 1
                    drops += 1
                    logger.warning(
                        "{}: connection dropped ({})", name, type(err).__name__
                    )
                    if drops > 2 or (bought + 1) * USD_PER_PICTURE > args.max_usd:
                        return 2
            else:
                logger.error("no paid key would make a picture")
                return 2
            bought += 1
        write_webp(original.read_bytes(), name, args.out)
        logger.success("{} ({} bought this run)", name, bought)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
