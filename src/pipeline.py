"""Build rolling scores from complete, non-overlapping windows."""

import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from src.data import clean, labeled, DATES, DAY
from src.policies import compare

FEATURES = ["days", "orders", "sales_gbp", "credits", "units", "countries", "q4"]


def matrix(x):
    a = x[FEATURES]
    return np.sign(a) * np.log1p(a.abs())


def fit(train, test):
    assert pd.Timestamp(train.window.max()) + 90 * DAY <= pd.Timestamp(
        test.window.min()
    )
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000))
    model.fit(matrix(train), train.churn)
    out = test.copy()
    out["risk"] = model.predict_proba(matrix(test))[:, 1].round(8)
    bins = train.groupby(train.days // 15).churn.agg(["sum", "size"])
    rates = (bins["sum"] + 5 * train.churn.mean()) / (bins["size"] + 5)
    out["baseline"] = (test.days // 15).map(rates).fillna(train.churn.mean()).round(8)
    return out


def metrics(y, p):
    return [average_precision_score(y, p), roc_auc_score(y, p), brier_score_loss(y, p)]


def build(d):
    Path("artifacts").mkdir(exist_ok=True)
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    assert d.InvoiceDate.max() >= DATES[-1] + 90 * DAY
    frames = [labeled(d, t) for t in DATES]
    pd.concat(frames).to_csv("data/processed/snapshots.csv", index=False)
    frames[-1].drop(columns="churn").to_csv("data/processed/customers.csv", index=False)
    scores = []
    for i in range(2, len(frames)):
        x = fit(pd.concat(frames[:i]), frames[i])
        print(x.window.iloc[0], len(x), x.churn.mean())
        for k in ["baseline", "risk"]:
            print(k, metrics(x.churn, x[k]))
        print(compare(x)[1].to_string(index=False))
        scores.append(x)
    pd.concat(scores).to_parquet(
        "artifacts/scores.parquet", index=False, compression="zstd"
    )


if __name__ == "__main__":
    raw = pd.concat(
        pd.read_excel(
            sys.argv[1] if len(sys.argv) > 1 else "data/raw/online_retail_II.xlsx",
            sheet_name=None,
        )
    )
    d, audit = clean(raw)
    print(audit)
    Path("artifacts").mkdir(exist_ok=True)
    audit.to_csv("artifacts/audit.csv")
    build(d)
