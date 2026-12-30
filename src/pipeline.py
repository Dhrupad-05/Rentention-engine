"""Build rolling scores from complete, non-overlapping windows."""

import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from src.data import clean, audit_returns, labeled, DATES, DAY
from src.policies import compare

FEATURES = ["days", "orders", "sales_gbp", "credits", "units", "countries", "q4"]


def matrix(x):
    a = x[FEATURES]
    return np.sign(a) * np.log1p(a.abs())


def check_windows(dates, through):
    dates = pd.DatetimeIndex(dates)
    if dates.empty or dates.hasnans or (dates[:-1] + 90 * DAY > dates[1:]).any():
        raise ValueError("Expected ordered, non-overlapping 90-day outcomes")
    if dates[-1] + 90 * DAY > through:
        raise ValueError("Incomplete final outcome")


def fit(train, test, *, return_model=False):
    check_windows(
        sorted(pd.to_datetime(train.window.unique())), pd.Timestamp(test.window.min())
    )
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000))
    model.fit(matrix(train), train.churn)
    out = test.copy()
    out["risk"] = model.predict_proba(matrix(test))[:, 1].round(8)
    bins = train.groupby(train.days // 15).churn.agg(["sum", "size"])
    rates = (bins["sum"] + 5 * train.churn.mean()) / (bins["size"] + 5)
    out["baseline"] = (test.days // 15).map(rates).fillna(train.churn.mean()).round(8)
    return (out, model) if return_model else out


def metrics(y, p):
    return [average_precision_score(y, p), roc_auc_score(y, p), brier_score_loss(y, p)]


def build(d):
    Path("artifacts").mkdir(exist_ok=True)
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    check_windows(DATES, d.InvoiceDate.max())
    audit_returns(d)
    frames = [labeled(d, t) for t in DATES]
    pd.concat(frames).to_csv("data/processed/snapshots.csv", index=False)
    frames[-1].drop(columns="churn").to_csv("data/processed/customers.csv", index=False)
    score_frames(frames)


def linear_shap(model, train, x):
    """Exact interventional SHAP for a linear logit with the training fold as background."""
    scaler, logistic = model.steps[0][1], model.steps[1][1]
    background = scaler.transform(matrix(train)).mean(axis=0)
    contributions = (scaler.transform(matrix(x)) - background) * logistic.coef_[0]
    base = logistic.intercept_[0] + background @ logistic.coef_[0]
    np.testing.assert_allclose(
        base + contributions.sum(axis=1), model.decision_function(matrix(x)), atol=1e-10
    )
    return pd.DataFrame(contributions, index=x.index, columns=FEATURES)


def score_frames(frames):
    scores = []
    frozen = []
    globals_ = []
    for i in range(1, len(frames)):
        train = pd.concat(frames[:i])
        x, model = fit(train, frames[i], return_model=True)
        if i + 1 < len(frames):
            pair = pd.concat(frames[i : i + 2], ignore_index=True)
            pair["risk"] = model.predict_proba(matrix(pair))[:, 1].round(8)
            frozen.append(
                pair[["window", "id", "risk", "churn"]].assign(
                    validation=x.window.iloc[0]
                )
            )
        if i == 1:
            continue
        local = linear_shap(model, train, x)
        globals_.append(local.abs().mean().rename(x.window.iloc[0]))
        x = x.join(local.add_prefix("shap_"))
        x["base_log_odds"] = model.decision_function(matrix(train)).mean()
        print(x.window.iloc[0], len(x), x.churn.mean())
        for k in ["baseline", "risk"]:
            print(k, metrics(x.churn, x[k]))
        print(compare(x)[1].to_string(index=False))
        scores.append(x)
    pd.concat(frozen).to_csv("data/processed/frozen.csv", index=False)
    pd.DataFrame(globals_).to_csv("artifacts/shap_global.csv", index_label="window")
    pd.concat(scores).to_parquet(
        "artifacts/scores.parquet", index=False, compression="zstd"
    )


if __name__ == "__main__":
    raw = pd.concat(
        pd.read_excel(
            sys.argv[1] if len(sys.argv) > 1 else "data/raw/online_retail_II.xlsx",
            sheet_name=None,
            engine="calamine",
        )
    )
    d, audit = clean(raw)
    print(audit)
    Path("artifacts").mkdir(exist_ok=True)
    audit.to_csv("artifacts/audit.csv")
    build(d)
