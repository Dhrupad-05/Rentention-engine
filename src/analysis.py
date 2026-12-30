"""Out-of-time calibration, customer slices and conditional profit uncertainty."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from src.pipeline import fit, metrics
from src.policies import compare


def ece(y, p):
    bins = np.minimum((10 * np.asarray(p)).astype(int), 9)
    return abs(np.bincount(bins, weights=np.asarray(y) - np.asarray(p))).sum() / len(y)


def logit(p):
    p = np.clip(np.asarray(p), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p)).reshape(-1, 1)


def intervals(x, draws=1000):
    d, r = compare(x)
    contributions = (
        d[r.Policy.tolist()].to_numpy()
        * (d.churn * d.spend * 0.075 - 15).to_numpy()[:, None]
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
    groups = []
    ci = []
    calibration = []
    perf = []
    for w, x in scores.groupby("window"):
        prior = history[history.window < w]
        v = prior.window.max()
        train = prior[prior.window < v]
        val = fit(train, prior[prior.window == v])
        held = fit(train, x)
        platt = LogisticRegression().fit(logit(val.risk), val.churn)
        p = platt.predict_proba(logit(held.risk))[:, 1]
        calibration.append([w, v, ece(x.churn, held.risk), ece(x.churn, p)])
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
                calibration, columns=["window", "validation", "Before", "After"]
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
    ]:
        table.to_csv(f"artifacts/{name}.csv", index=False, float_format="%.6f")


if __name__ == "__main__":
    analyze()
