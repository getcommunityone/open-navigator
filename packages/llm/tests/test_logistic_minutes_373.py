"""#373: the students' logistic regression, on a small synthetic frame kept in this test (never a served path)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from llm.learn import logistic_minutes as lm


def _rows(n: int, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    population = rng.choice([5_000, 30_000, 120_000, 400_000], size=n)
    jtype = rng.choice(["city", "county"], size=n)
    # Bigger places publish faster, by construction, so the fitted odds ratio has a known direction.
    lag = np.where(population >= 120_000, rng.integers(5, 25, n), rng.integers(20, 90, n))
    return pd.DataFrame({"jurisdiction_id": [f"j{i}" for i in range(n)], "median_lag_days": lag, "sample_n": 6,
                         "population": population, "jurisdiction_type": jtype})


def test_population_tiers():
    assert [lm.population_tier(p) for p in (9_999, 10_000, 249_999, 250_000, None)] == [
        "under_10k", "10k_50k", "50k_250k", "250k_plus", "unknown"]


def test_fits_and_reports_odds_ratios_and_test_metrics():
    x, y = lm.build_frame(_rows(200))
    r = lm.fit_and_report(x, y, seed=3)
    assert r.n_train + r.n_test == 200 and 0 < r.positive_share < 1
    assert r.odds_ratios["pop_250k_plus"] > 1 > r.odds_ratios["pop_under_10k"]
    assert r.accuracy >= r.baseline_accuracy and r.roc_auc > 0.8
    assert 0 <= r.precision <= 1 and 0 <= r.recall <= 1


def test_refuses_too_few_rows():
    x, y = lm.build_frame(_rows(lm.MIN_ROWS - 1))
    with pytest.raises(lm.TooFewRows, match="at least"):
        lm.fit_and_report(x, y)


def test_refuses_a_single_class():
    rows = _rows(60)
    rows["median_lag_days"] = 10
    x, y = lm.build_frame(rows)
    with pytest.raises(lm.TooFewRows, match="each class"):
        lm.fit_and_report(x, y)


def test_print_report(capsys):
    x, y = lm.build_frame(_rows(120))
    lm.print_report(lm.fit_and_report(x, y))
    out = capsys.readouterr().out
    assert "Baseline" in out and "Odds ratios" in out and "ROC AUC" in out
