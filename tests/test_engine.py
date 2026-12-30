import pandas as pd
from src.data import clean, snapshot, labeled, DATES, DAY
from src.policies import compare
from src.pipeline import fit


def sample():
    t = DATES[-1]
    rows = [
        ["1", "X", "item", 2, t - 40 * DAY, 10, 1, "UK"],
        ["C1", "X", "item", -2, t + DAY, 10, 1, "UK"],
        ["2", "X", "item", 1, t + 90 * DAY, 10, 1, "UK"],
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "Invoice",
            "StockCode",
            "Description",
            "Quantity",
            "InvoiceDate",
            "Price",
            "Customer ID",
            "Country",
        ],
    )


def test_audit():
    a = sample()
    d, r = clean(pd.concat([a, a.iloc[:1]], keys=[0, 1]))
    assert r.loc["sheet overlap", "size"] == 1 and d.amount.sum() == 10000


def test_future():
    t = DATES[-1]
    d, _ = clean(pd.concat([sample()], keys=[0]))
    pd.testing.assert_frame_equal(snapshot(d, t), snapshot(d[d.InvoiceDate < t], t))
    assert labeled(d, t).churn.item() == 1
    d.loc[d.Invoice == "2", "InvoiceDate"] = t
    assert labeled(d, t).churn.item() == 1  # subsequent matching credit
    d.loc[d.Invoice == "2", "StockCode"] = "Y"
    assert labeled(d, t).churn.item() == 0
    assert all(DATES[:-1] + 90 * DAY <= DATES[1:])


def test_policy():
    d = pd.DataFrame(
        dict(id=[2, 1], spend=[200, 1000], risk=[0.5, 0.5], days=[80, 80], churn=[1, 0])
    )
    picked, r = compare(d, 50)
    assert picked.iloc[0, -3:].all() and r.Profit.eq(-15).all()
    assert compare(d, 100, save=0)[1].iloc[-1].Contacts == 0
    assert compare(d, 0)[1].ROI.isna().all()


def test_predictions_ignore_future():
    from src.pipeline import fit

    t = DATES[-1]
    d, _ = clean(pd.concat([sample()], keys=[0]))
    inputs = snapshot(d, t)
    train = pd.concat([inputs, inputs], ignore_index=True).assign(
        window="2010-06-01", churn=[0, 1], orders=[1, 4]
    )
    changed = d.copy()
    changed.loc[changed.InvoiceDate >= t, "amount"] = 999999
    pd.testing.assert_frame_equal(fit(train, inputs), fit(train, snapshot(changed, t)))


def test_artifacts():
    from src.analysis import ece

    assert ece([1, 0], [1.0, 0.0]) == 0
    scores = pd.read_parquet("artifacts/scores.parquet")
    assert not scores.duplicated(["window", "id"]).any()
    expected = pd.read_csv("artifacts/intervals.csv")
    for w, x in scores.groupby("window"):
        import numpy as np

        np.testing.assert_allclose(
            compare(x)[1].Profit, expected[expected.window == w].Profit, atol=1e-5
        )


def test_partial_and_excess_returns():
    from src.data import purchases, credit_ledger

    raw = sample()
    raw.loc[2, "InvoiceDate"] = DATES[-1] - 35 * DAY
    raw.loc[1, "Quantity"] = -2
    d, _ = clean(pd.concat([raw], keys=[0]))
    kept = purchases(d)
    assert kept.Invoice.tolist() == ["1"] and kept.Quantity.item() == 1
    assert kept.amount.item() == 10000
    raw.loc[1, "Quantity"] = -5
    d, _ = clean(pd.concat([raw], keys=[0]))
    ledger = credit_ledger(d)
    assert ledger.loc[ledger.sale_id.isna(), "units"].sum() == 2
    assert purchases(d).empty


def test_reject_leaky_or_incomplete_folds():
    import pytest
    from src.pipeline import check_windows

    t = DATES[1]
    for dates in [[t, t + 89 * DAY], [t, t], [t, t - 91 * DAY], [t + 1 * DAY]]:
        with pytest.raises(ValueError):
            check_windows(dates, t + 90 * DAY)


def test_future_credit_is_not_knowable():
    t = DATES[-1]
    raw = sample()
    d, _ = clean(pd.concat([raw], keys=[0]))
    assert snapshot(d, t).units.item() == 2
    raw.loc[1, "InvoiceDate"] = t - DAY
    d, _ = clean(pd.concat([raw], keys=[0]))
    assert snapshot(d, t).empty


def test_drift_and_explanation_reconstruction():
    from src.diagnostics import drift
    from scipy.special import expit
    import numpy as np

    a = pd.Series([1.0] * 40)
    assert drift(a, a) == (0, 0)
    psi, ks = drift(a, a + 1)
    assert psi > 0 and ks == 1
    x = pd.read_parquet("artifacts/scores.parquet")
    phi = x.filter(regex="^shap_")
    assert phi.shape[1] == 7 and not phi.isna().any().any()
    np.testing.assert_allclose(
        expit(x.base_log_odds + phi.sum(axis=1)), x.risk, atol=6e-9, rtol=0
    )


def test_no_credit_can_match_same_time_or_future():
    from src.data import credit_ledger

    a = sample()
    a.loc[0, "InvoiceDate"] = a.loc[1, "InvoiceDate"]
    d, _ = clean(pd.concat([a], keys=[0]))
    assert credit_ledger(d).sale_id.isna().all()


def test_calibration_bins():
    from src.analysis import ece

    x = pd.read_parquet("artifacts/scores.parquet")
    stats = pd.read_csv("artifacts/calibration.csv").set_index("window")
    for w, g in x.groupby("window"):
        assert abs(stats.loc[w, "deployed_ECE"] - ece(g.churn, g.risk)) < 1e-6


def test_recent_purchase_resets_days_but_not_eligibility():
    t = DATES[-1]
    raw = sample()
    raw.loc[2, "InvoiceDate"] = t - 2 * DAY
    d, _ = clean(pd.concat([raw], keys=[0]))
    x = snapshot(d, t)
    assert x.days.item() == 2 and x.orders.item() == 1 and x.spend.item() == 45
    assert snapshot(d[d.Invoice == "2"], t).empty
    d.loc[d.Invoice == "C1", "InvoiceDate"] = t - DAY
    d.loc[d.Invoice == "C1", "Quantity"] = -1
    assert snapshot(d, t).days.item() == 40


def test_postage_is_cash_but_never_a_product_or_return_visit():
    t = DATES[-1]
    raw = sample()
    raw.loc[2, ["StockCode", "InvoiceDate"]] = ["POST", t - DAY]
    d, audit = clean(pd.concat([raw], keys=[0]))
    assert audit.loc["sales", "size"] == 2
    x = snapshot(d, t)
    assert x.days.item() == 40 and x.spend.item() == 30
    d.loc[d.Invoice == "2", "InvoiceDate"] = t + 89 * DAY
    assert labeled(d, t).churn.item() == 1
    d.loc[d.Invoice == "2", "StockCode"] = "Y"
    assert labeled(d, t).churn.item() == 0


def test_forecast_blind_to_outcomes_and_cap_ties():
    from src.benchmarks import benchmarks

    x = pd.DataFrame(
        dict(
            id=[2, 1],
            days=[60, 60],
            risk=[0.5, 0.5],
            baseline=[0.3, 0.3],
            spend=[1000, 1000],
            churn=[0, 1],
        )
    )
    d, _ = compare(x, 50)
    assert d.loc[1, "C · Value"] and not d.loc[2, "C · Value"]
    a = benchmarks(x, 50)
    b = benchmarks(x.assign(churn=0), 50)
    assert a["C forecast"] == b["C forecast"] == 22.5
    assert a["C simulated"] == 60 and b["C simulated"] == -15
    assert a["C without top five"] == 0 and b["C without top five"] == -15


def test_intervals_follow_scenario():
    from src.analysis import intervals

    x = pd.DataFrame(dict(id=[1], days=[40], risk=[0.9], spend=[1000], churn=[1]))
    stats = intervals(x, draws=10, budget=100, cost=10, margin=50, save=20)
    assert (stats[["Profit", "lower", "upper"]] == 90).all().all()


def test_backtest_artifacts_and_readme():
    from src.pipeline import metrics
    from src.benchmarks import benchmarks
    from pathlib import Path
    import numpy as np

    scores = pd.read_parquet("artifacts/scores.parquet")
    perf = pd.read_csv("artifacts/performance.csv")
    rules = pd.read_csv("artifacts/benchmarks.csv").set_index("window")
    assert "q4" not in pd.read_csv("artifacts/drift.csv").feature.values
    readme = Path("README.md").read_text(encoding="utf8")
    for w, g in scores.groupby("window"):
        for m in ["baseline", "risk"]:
            row = perf[(perf.Model == m) & (perf.window == w)].iloc[0]
            np.testing.assert_allclose(
                metrics(g.churn, g[m]), [row.AP, row["ROC AUC"], row.Brier], atol=1e-6
            )
        for k, v in benchmarks(g).items():
            assert abs(rules.loc[w, k] - v) < 1e-5
        assert f"| {w} | {len(g):,} |" in readme
        assert f"${rules.loc[w,'C simulated']:,.0f}" in readme
