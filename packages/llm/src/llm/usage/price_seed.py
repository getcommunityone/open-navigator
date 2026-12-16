"""Turn ``prices.yaml`` into the dbt price seeds (#2072).

    python -m llm.usage.price_seed            # check: exit 1 when the committed seeds differ
    python -m llm.usage.price_seed --write    # rewrite the two CSVs in dbt_project/seeds/

Two seeds, read by the ``llm_call_cost`` mart so that SQL prices a call the way
:func:`llm.usage.prices.call_cost_usd` does:

* ``llm_model_price``: one row per (model_key, api_mode, rate_window). ``rate_window`` is ``all`` for a flat
  rate, or ``peak`` / ``off_peak`` for a model priced by time of day (DeepSeek).
* ``llm_price_peak_window``: one row per (model_key, ISO weekday, UTC start, UTC end) of a peak window.

Only entries ``model_price`` would accept (sourced, dated, input and output rate present) are written.
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path
from typing import Any

from loguru import logger

from llm.usage.prices import _WEEKDAYS, PRICES_FILE, _positive, _sourced, load_prices

SEEDS_DIR = Path(__file__).resolve().parents[5] / "dbt_project" / "seeds"
MODEL_PRICE_CSV = "llm_model_price.csv"
PEAK_WINDOW_CSV = "llm_price_peak_window.csv"
MODEL_PRICE_COLUMNS = (
    "model_key", "api_mode", "rate_window", "input_usd_per_1m", "cached_input_usd_per_1m",
    "output_usd_per_1m", "source", "read_date", "valid_until", "audio_input_usd_per_1m",
)  # fmt: skip
PEAK_WINDOW_COLUMNS = ("model_key", "weekday", "start_utc", "end_utc")
API_MODES = ("interactive", "batch")


def _num(value: Any) -> str:
    return (
        ""
        if value is None
        else repr(float(value))
        if not float(value).is_integer()
        else f"{float(value):g}"
    )


def _rate_row(
    key: str, mode: str, window: str, rates: dict[str, Any], entry: dict[str, Any]
) -> list[str] | None:
    if not all(
        _positive(rates.get(k)) for k in ("input_usd_per_1m", "output_usd_per_1m")
    ):
        return None
    return [
        key, mode, window,
        _num(rates["input_usd_per_1m"]), _num(rates.get("cached_input_usd_per_1m")),
        _num(rates["output_usd_per_1m"]), str(entry["source"]), str(entry["read_date"]),
        str(entry.get("valid_until") or ""), _num(rates.get("audio_input_usd_per_1m")),
    ]  # fmt: skip


def build_rows(prices: dict[str, Any]) -> tuple[list[list[str]], list[list[str]]]:
    """(model price rows, peak window rows), sorted so the CSV is stable."""
    price_rows: list[list[str]] = []
    window_rows: list[list[str]] = []
    for key, entry in sorted((prices.get("models") or {}).items()):
        if not _sourced(entry):
            continue
        peak = entry.get("peak")
        timed = False
        for mode in API_MODES:
            rates = entry.get(mode)
            if not isinstance(rates, dict):
                continue
            flat = {k: v for k, v in rates.items() if k != "off_peak"}
            if isinstance(peak, dict) and isinstance(rates.get("off_peak"), dict):
                timed = True
                pairs = [("peak", flat), ("off_peak", rates["off_peak"])]
            else:
                pairs = [("all", flat)]
            for window, rate in pairs:
                row = _rate_row(key, mode, window, rate, entry)
                if row:
                    price_rows.append(row)
        if timed:
            days = peak.get("days") or _WEEKDAYS
            for day in sorted(
                {_WEEKDAYS.index(str(d).strip().lower()[:3]) + 1 for d in days}
            ):
                for window in peak.get("hours_utc") or []:
                    start, end = (part.strip() for part in str(window).split("-", 1))
                    window_rows.append([key, str(day), f"{start}:00", f"{end}:00"])
    return price_rows, window_rows


def _render(columns: tuple[str, ...], rows: list[list[str]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return out.getvalue()


def render_seeds(prices: dict[str, Any]) -> dict[str, str]:
    """File name -> CSV text for both seeds."""
    price_rows, window_rows = build_rows(prices)
    return {
        MODEL_PRICE_CSV: _render(MODEL_PRICE_COLUMNS, price_rows),
        PEAK_WINDOW_CSV: _render(PEAK_WINDOW_COLUMNS, window_rows),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--write",
        action="store_true",
        help="rewrite the seed CSVs (default: check only)",
    )
    parser.add_argument("--prices", type=Path, default=PRICES_FILE)
    parser.add_argument("--seeds-dir", type=Path, default=SEEDS_DIR)
    args = parser.parse_args(argv)

    rendered = render_seeds(load_prices(args.prices))
    stale = []
    for name, text in rendered.items():
        path = args.seeds_dir / name
        if args.write:
            path.write_text(text, encoding="utf-8")
            logger.success("wrote {} ({} rows)", path, text.count("\n") - 1)
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            stale.append(name)
    if stale:
        logger.error(
            "seeds differ from prices.yaml: {}. Run python -m llm.usage.price_seed --write",
            stale,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
