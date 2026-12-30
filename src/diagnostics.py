"""Offline diagnostics. No model or policy selection."""

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp


def drift(reference, current):
    # Cut at reference quantiles only. Keep a boundary above tied minima.
    edges = np.unique(np.quantile(reference, np.arange(1, 10) / 10))
    edges = edges[edges < np.max(reference)]
    if len(edges) == 0:
        edges = np.array(
            [reference.min(), np.nextafter(float(reference.min()), np.inf)]
        )
        edges[0] = np.nextafter(float(reference.min()), -np.inf)

    def frequencies(values):
        counts = (
            np.bincount(
                np.searchsorted(edges, values, side="left"), minlength=len(edges) + 1
            )
            + 0.5
        )
        return counts / counts.sum()

    a, b = frequencies(reference), frequencies(current)
    return (
        float(((b - a) * np.log(b / a)).sum()),
        ks_2samp(reference, current, method="asymp").statistic,
    )


def drift_report(history, features):
    # Calendar membership is deterministic within each cohort.
    features = [f for f in features if f != "q4"]
    rows = []
    for w, x in history.groupby("window"):
        if w in sorted(history.window.unique())[:2]:
            continue
        prior = history[history.window < w]
        for label, ref in [
            ("earlier cohorts", prior),
            ("previous cohort", prior[prior.window == prior.window.max()]),
        ]:
            for feature in features:
                rows.append(
                    [
                        w,
                        label,
                        feature,
                        len(ref),
                        len(x),
                        *drift(ref[feature], x[feature]),
                    ]
                )
    for feature in features:
        a, b = history[history.q4 == 0], history[history.q4 == 1]
        rows.append(
            [
                "Q4",
                "all non-Q4 (retrospective)",
                feature,
                len(a),
                len(b),
                *drift(a[feature], b[feature]),
            ]
        )
    return pd.DataFrame(
        rows,
        columns=[
            "window",
            "reference",
            "feature",
            "reference_n",
            "current_n",
            "PSI",
            "KS",
        ],
    )


def calibration_bins(w, name, y, p):
    frame = pd.DataFrame({"observed": np.asarray(y), "predicted": np.asarray(p)})
    bins = frame.groupby(np.minimum((frame.predicted * 10).astype(int), 9)).agg(
        n=("observed", "size"),
        observed=("observed", "mean"),
        predicted=("predicted", "mean"),
    )
    bins.index.name = "decile_index"
    return bins.reset_index().assign(window=w, model=name)
