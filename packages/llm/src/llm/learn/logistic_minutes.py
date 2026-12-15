"""A logistic regression trained on real labels, for students (#373; students' guide, section 6).

Question: does a government usually publish its meeting minutes within 30 days of the meeting?

- **Label:** ``public.jurisdiction_minutes_publish_lag.median_lag_days <= 30`` (one row per government with at least 5
  published minutes; the mart publishes nothing for fewer).
- **Features:** from ``public.jurisdictions``: a population tier (under 10k, 10k to 50k, 50k to 250k, 250k and over) and
  the government type (city, county, ...), one-hot encoded.

It splits the rows into train and test sets (stratified), fits scikit-learn's ``LogisticRegression`` on the train set,
and prints the class balance, each coefficient as an **odds ratio**, and accuracy, precision, recall and ROC AUC on the
held-out test set. Compare them with the baseline (always guess the larger class) before believing any of it.

It refuses to fit with fewer than ``MIN_ROWS`` rows, or without both classes in each split, and says so: a model on a
handful of governments would only describe those few. Reads ``public`` marts only; writes nothing.

    python -m llm.learn.logistic_minutes                  # the local warehouse (OPEN_NAVIGATOR_DATABASE_URL)
    python -m llm.learn.logistic_minutes --test-size 0.3 --seed 7
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass

import pandas as pd
from loguru import logger

MIN_ROWS = 30
LAG_DAYS = 30
POPULATION_TIERS = [(10_000, "under_10k"), (50_000, "10k_50k"), (250_000, "50k_250k"), (math.inf, "250k_plus")]

QUERY = """
    SELECT l.jurisdiction_id, l.median_lag_days, l.sample_n, j.population, j.jurisdiction_type::text AS jurisdiction_type
    FROM public.jurisdiction_minutes_publish_lag l
    JOIN public.jurisdictions j ON j.jurisdiction_id = l.jurisdiction_id
    WHERE l.median_lag_days IS NOT NULL
"""


class TooFewRows(ValueError):
    """Not enough labelled rows (or one class missing) to fit and test honestly."""


def population_tier(population: float | None) -> str:
    if population is None or (isinstance(population, float) and math.isnan(population)):
        return "unknown"
    for upper, name in POPULATION_TIERS:
        if population < upper:
            return name
    return POPULATION_TIERS[-1][1]


def build_frame(rows: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Features (one-hot population tier and government type) and the label (published within ``LAG_DAYS``)."""
    feats = pd.DataFrame(
        {
            "population_tier": rows["population"].map(population_tier),
            "jurisdiction_type": rows["jurisdiction_type"].fillna("unknown"),
        }
    )
    x = pd.get_dummies(feats, prefix=["pop", "type"], dtype=float)
    y = (rows["median_lag_days"] <= LAG_DAYS).astype(int)
    return x, y


@dataclass
class Report:
    n_train: int
    n_test: int
    positive_share: float
    baseline_accuracy: float
    accuracy: float
    precision: float
    recall: float
    roc_auc: float | None
    odds_ratios: dict[str, float]


def fit_and_report(x: pd.DataFrame, y: pd.Series, *, test_size: float = 0.25, seed: int = 0) -> Report:
    """Fit on a stratified train split and score the held-out test split."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import (
        accuracy_score,
        precision_score,
        recall_score,
        roc_auc_score,
    )
    from sklearn.model_selection import train_test_split

    if len(y) < MIN_ROWS:
        raise TooFewRows(f"{len(y)} labelled rows; at least {MIN_ROWS} are needed to fit and test honestly")
    counts = y.value_counts()
    if len(counts) < 2 or counts.min() < 4:
        raise TooFewRows(f"each class needs at least 4 rows (got {counts.to_dict()})")
    x_tr, x_te, y_tr, y_te = train_test_split(x, y, test_size=test_size, random_state=seed, stratify=y)
    if y_tr.nunique() < 2 or y_te.nunique() < 2:
        raise TooFewRows("a split ended up with one class only; use more rows or a different --test-size")
    model = LogisticRegression(max_iter=1000)
    model.fit(x_tr, y_tr)
    pred = model.predict(x_te)
    proba = model.predict_proba(x_te)[:, 1]
    majority = int(y_tr.mean() >= 0.5)
    return Report(
        n_train=len(y_tr),
        n_test=len(y_te),
        positive_share=float(y.mean()),
        baseline_accuracy=float((y_te == majority).mean()),
        accuracy=float(accuracy_score(y_te, pred)),
        precision=float(precision_score(y_te, pred, zero_division=0)),
        recall=float(recall_score(y_te, pred, zero_division=0)),
        roc_auc=float(roc_auc_score(y_te, proba)),
        odds_ratios={name: float(math.exp(c)) for name, c in zip(x.columns, model.coef_[0], strict=True)},
    )


def print_report(r: Report) -> None:
    print(f"Rows: {r.n_train} train, {r.n_test} test. Published within {LAG_DAYS} days: {r.positive_share:.0%} of all rows.")
    print(f"Baseline (always guess the larger class): accuracy {r.baseline_accuracy:.2f}")
    print(f"Model on the test set: accuracy {r.accuracy:.2f}, precision {r.precision:.2f}, recall {r.recall:.2f}, "
          f"ROC AUC {r.roc_auc:.2f}")
    print("Odds ratios (above 1: more likely to publish within the window; below 1: less likely):")
    for name, ratio in sorted(r.odds_ratios.items(), key=lambda kv: -kv[1]):
        print(f"  {name:<28} {ratio:6.2f}")


def load_rows(database_url: str) -> pd.DataFrame:
    import psycopg2

    with psycopg2.connect(database_url) as conn:
        return pd.read_sql_query(QUERY, conn)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Logistic regression: minutes published within 30 days (#373).")
    p.add_argument("--database-url", default="", help="Default: OPEN_NAVIGATOR_DATABASE_URL (the local warehouse)")
    p.add_argument("--test-size", type=float, default=0.25)
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args(argv)
    from llm.gemini.analyze_backlog import _resolve_database_url

    rows = load_rows(_resolve_database_url(args.database_url))
    x, y = build_frame(rows)
    try:
        report = fit_and_report(x, y, test_size=args.test_size, seed=args.seed)
    except TooFewRows as exc:
        logger.warning("Not fitting: {}", exc)
        return 2
    print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
