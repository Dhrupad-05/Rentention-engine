"""Run python -m src.audit_snapshot after rebuilding scores. No model fitting."""

import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from src.data import (
    clean,
    credit_ledger,
    snapshot,
    DATES,
    DAY,
    merchandise,
    purchases,
    NON_PRODUCT,
)

ROOT = Path("artifacts")


def generate(workbook):
    raw = pd.concat(pd.read_excel(workbook, sheet_name=None, engine="calamine"))
    d, audit = clean(raw)
    del raw
    pd.testing.assert_frame_equal(audit, pd.read_csv(ROOT / "audit.csv", index_col=0))
    scores = pd.read_parquet(ROOT / "scores.parquet")
    history = pd.read_csv("data/processed/snapshots.csv")
    adjustments = d[d.StockCode.isin(NON_PRODUCT)]
    adjustments.groupby("StockCode").amount.agg(["size", "sum"]).to_csv(
        ROOT / "non_product.csv"
    )
    counts = {}
    exclusions = {}
    for t in DATES:
        w = str(t.date())
        # Rebuild with every transaction at or after prediction physically absent.
        before = (
            snapshot(d[d.InvoiceDate < t], t).sort_values("id").reset_index(drop=True)
        )
        for saved in ([history, scores] if t in DATES[2:] else [history]):
            actual = (
                saved.loc[saved.window == w, before.columns]
                .sort_values("id")
                .reset_index(drop=True)
            )
            pd.testing.assert_frame_equal(
                before, actual, check_dtype=False, rtol=0, atol=1e-8
            )
        counts[w] = len(before)
        h = merchandise(d[(d.InvoiceDate >= t - 180 * DAY) & (d.InvoiceDate < t)])
        exclusions[w] = int(purchases(h).id.nunique() - len(before))
    ledger = credit_ledger(d)
    lag = (ledger.posted - ledger.sold) / DAY
    bins = [0, 7, 14, 30, 60, 90, 180, np.inf]
    labels = ["0–7", "7–14", "14–30", "30–60", "60–90", "90–180", "180+"]
    dist = pd.cut(lag, bins, right=False, labels=labels).value_counts(sort=False)
    matched = ledger.dropna(subset=["sale_id"]).groupby("sale_id").units.sum()
    stats = {
        "returned": int(ledger.units.sum()),
        "unmatched": int(ledger.loc[lag.isna(), "units"].sum()),
        "partial": int((matched < d.Quantity.reindex(matched.index)).sum()),
        "median": lag.median(),
        "p95": lag.quantile(0.95),
        "delays": {label: int(n) for label, n in dist.items()},
        "missing": int(d.id.isna().sum()),
        "duplicates": int(history.duplicated(["window", "id"]).sum()),
        "replayed": counts,
        "recent_only": exclusions,
        "non_product_lines": len(adjustments),
        "non_product_gbp": adjustments.amount.sum() / 1000,
        "files": {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in sorted(
                [p.name for p in ROOT.glob("*.csv")] + ["scores.parquet"]
            )
        },
    }
    if stats["returned"] != -d.loc[d.credit, "Quantity"].sum():
        raise ValueError("Credit units do not reconcile")
    (ROOT / "audit_checks.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    generate("data/raw/online_retail_II.xlsx")
