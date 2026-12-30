"""Out-of-time calibration, customer slices and conditional profit uncertainty."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from src.pipeline import FEATURES, metrics, check_windows
from src.diagnostics import calibration_bins, drift_report
from src.policies import compare
from src.benchmarks import benchmarks


def ece(y, p):
    bins = np.minimum((10 * np.asarray(p)).astype(int), 9)
    return abs(np.bincount(bins, weights=np.asarray(y) - np.asarray(p))).sum() / len(y)


def logit(p):
    p = np.clip(np.asarray(p), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p)).reshape(-1, 1)


def intervals(x, draws=1000, *, budget=10, cost=15, margin=30, save=25):
    d, r = compare(x, budget, cost, margin, save)
    contributions = (
        d[r.Policy.tolist()].to_numpy()
        * (d.churn * d.spend * (margin / 100) * (save / 100) - cost).to_numpy()[:, None]
    )
    rng = np.random.default_rng(42)
    sims = []
    for _ in range(draws):
        sims.append(contributions[rng.integers(len(x), size=len(x))].sum(axis=0))
    r[["lower", "upper"]] = np.quantile(sims, [0.025, 0.975], axis=0).T
    return r


def analyze():
    history = pd.read_csv("data/processed/snapshots.csv")
    scores = pd.read_parquet("artifacts/scores.parquet")
    frozen = pd.read_csv("data/processed/frozen.csv")
    bins = []
    drift_report(history, FEATURES + ["spend"]).to_csv(
        "artifacts/drift.csv", index=False
    )
    groups = []
    ci = []
    calibration = []
    perf = []
    rules = []
    for w, x in scores.groupby("window"):
        rules.append({"window": w, **benchmarks(x)})
        prior = history[history.window < w]
        v = prior.window.max()
        check_windows([v], pd.Timestamp(w))
        val = frozen[(frozen.validation == v) & (frozen.window == v)]
        held = (
            frozen[(frozen.validation == v) & (frozen.window == w)]
            .set_index("id")
            .loc[x.id]
        )
        if not np.array_equal(held.churn, x.churn):
            raise ValueError("Rebuild snapshots and scores together")
        platt = LogisticRegression().fit(logit(val.risk), val.churn)
        p = platt.predict_proba(logit(held.risk))[:, 1]
        calibration.append(
            [
                w,
                v,
                ece(x.churn, held.risk),
                ece(x.churn, p),
                ece(x.churn, x.risk),
                x.churn.mean(),
                x.risk.mean(),
                np.mean((x.churn.to_numpy() - held.risk.to_numpy()) ** 2),
                np.mean((x.churn.to_numpy() - p) ** 2),
            ]
        )
        for name, probs in [("deployed", x.risk), ("frozen", held.risk), ("platt", p)]:
            bins.append(calibration_bins(w, name, x.churn, probs))
        for name in ["baseline", "risk"]:
            perf.append([w, name, len(x), x.churn.mean(), *metrics(x.churn, x[name])])
        ci.append(intervals(x).assign(window=w))
        labels = [
            np.where(
                x.units >= prior.units.quantile(0.99), "Wholesale proxy", "Retail"
            ),
            np.where(x.orders > 1, "Repeat", "Single"),
            np.where(x.country == "United Kingdom", "UK", "International"),
        ]
        for label in labels:
            for name, g in x.groupby(label):
                groups.append(
                    [
                        w,
                        name,
                        len(g),
                        g.churn.mean(),
                        g.risk.mean(),
                        ((g.churn - g.risk) ** 2).mean(),
                    ]
                )
    for name, table in [
        (
            "segments",
            pd.DataFrame(
                groups, columns=["window", "Group", "N", "Churn", "Risk", "Brier"]
            ),
        ),
        (
            "calibration",
            pd.DataFrame(
                calibration,
                columns=[
                    "window",
                    "validation",
                    "Before",
                    "After",
                    "deployed_ECE",
                    "observed",
                    "predicted",
                    "Brier_before",
                    "Brier_after",
                ],
            ),
        ),
        (
            "performance",
            pd.DataFrame(
                perf,
                columns=["window", "Model", "N", "Churn", "AP", "ROC AUC", "Brier"],
            ),
        ),
        ("intervals", pd.concat(ci)),
        ("benchmarks", pd.DataFrame(rules)),
        ("reliability", pd.concat(bins)),
    ]:
        table.to_csv(f"artifacts/{name}.csv", index=False, float_format="%.6f")


if __name__ == "__main__":
    analyze()
