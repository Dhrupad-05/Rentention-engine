"""Audit signed revenue in thousandths of a pound. Keep returns at posting time."""

import numpy as np
import pandas as pd

DATES = pd.date_range("2010-06-01", periods=6, freq="3MS")
DAY = pd.Timedelta(days=1)


# Preserve these cash flows in the ledger. "M" is ambiguous, so disclose its impact.
NON_PRODUCT = {
    "ADJUST",
    "ADJUST2",
    "BANK CHARGES",
    "C2",
    "CRUK",
    "D",
    "DOT",
    "M",
    "POST",
    "TEST001",
    "TEST002",
}


def merchandise(d):
    return d.loc[~d.StockCode.isin(NON_PRODUCT)]


def clean(raw):
    d = raw.reset_index(drop=True).copy()
    cols = list(d)
    d["occurrence"] = d.groupby(
        [raw.index.get_level_values(0), *cols], dropna=False, sort=False
    ).cumcount()
    overlap = d.duplicated(cols + ["occurrence"])
    price = d.Price * 1000
    assert np.allclose(price, price.round(), rtol=0, atol=1e-5)
    d["amount"] = d.Quantity * price.round().astype("int64")
    d["credit"] = d.Invoice.astype(str).str.upper().str.startswith("C") | (
        d.Quantity < 0
    )
    reason = np.select(
        [
            overlap,
            d["Customer ID"].isna(),
            d.Price <= 0,
            d.Quantity.eq(0) | (d.credit & (d.Quantity > 0)),
            d.credit,
        ],
        [
            "sheet overlap",
            "anonymous",
            "nonpositive price",
            "invalid quantity",
            "credits",
        ],
        "sales",
    )
    audit = d.groupby(reason).amount.agg(["size", "sum"])
    assert audit["sum"].sum() == d.amount.sum() and audit["size"].sum() == len(d)
    audit.loc["input"] = [len(d), d.amount.sum()]
    d = d[np.isin(reason, ["sales", "credits"])].copy()
    d["id"] = d["Customer ID"].astype(int)
    assert (
        d.amount.sum() == audit.reindex(["sales", "credits"], fill_value=0)["sum"].sum()
    )
    return d.sort_values("InvoiceDate", kind="stable"), audit


def credit_ledger(d):
    """Allocate credits to preceding identical products, newest first, up to remaining units."""
    keys = ["id", "StockCode", "Price"]
    candidates = d.loc[
        pd.MultiIndex.from_frame(d[keys]).isin(
            pd.MultiIndex.from_frame(d.loc[d.credit, keys])
        )
    ]
    lots = {}
    events = []
    for idx, customer, sku, price, when, qty, credit in (
        candidates[keys + ["InvoiceDate", "Quantity", "credit"]]
        .sort_values(["InvoiceDate", "credit"], ascending=[True, False], kind="stable")
        .itertuples(name=None)
    ):
        stack = lots.setdefault((customer, sku, price), [])
        if not credit:
            stack.append([idx, when, qty])
            continue
        left = -qty
        while stack and left:
            sale, date, available = stack[-1]
            used = min(available, left)
            events.append((idx, when, sale, date, used))
            left -= used
            stack[-1][2] -= used
            if not stack[-1][2]:
                stack.pop()
        if left:
            events.append((idx, when, None, pd.NaT, left))
    return pd.DataFrame(
        events, columns=["credit_id", "posted", "sale_id", "sold", "units"]
    )


def purchases(h):
    applied = credit_ledger(h).groupby("sale_id").units.sum()
    sales = h.loc[~h.credit].copy()
    sales["Quantity"] -= applied.reindex(sales.index, fill_value=0).astype("int64")
    sales["amount"] = sales.Quantity * (sales.Price * 1000).round().astype("int64")
    return sales[sales.Quantity > 0]


def audit_returns(d):
    """Retrospective diagnostics only. Never join later credits into historical snapshots."""
    ledger = credit_ledger(d)
    ledger.to_csv("data/processed/credit_ledger.csv", index=False)
    matched = ledger.dropna(subset=["sale_id"])
    lag = (matched.posted - matched.sold).dt.total_seconds() / 86400
    assert ledger.units.sum() == -d.loc[d.credit, "Quantity"].sum()
    stats = pd.Series(
        {
            "credits": int(d.credit.sum()),
            "returned_units": ledger.units.sum(),
            "unallocated_units": ledger.loc[ledger.sale_id.isna(), "units"].sum(),
            "unallocated_lines_including_partial": ledger.loc[
                ledger.sale_id.isna(), "credit_id"
            ].nunique(),
            "median_days_per_match": lag.median(),
            "p95_days_per_match": lag.quantile(0.95),
            "partial_sale_lines": (
                matched.groupby("sale_id").units.sum()
                < d.Quantity.reindex(matched.sale_id.unique()).sort_index()
            ).sum(),
        }
    )
    stats.to_csv("artifacts/returns.csv", header=["value"])
    d.groupby(d.InvoiceDate.dt.to_period("M")).amount.agg(["size", "sum"]).to_csv(
        "artifacts/monthly.csv"
    )
    rows = []
    for t in DATES:
        for delay in [0, 14, 30, 45, 60]:
            late = matched[
                (matched.sold >= t - 180 * DAY)
                & (matched.sold < t - delay * DAY)
                & (matched.posted >= t)
            ]
            rows.append([t.date(), delay, late.sale_id.nunique(), late.units.sum()])
    pd.DataFrame(
        rows,
        columns=[
            "cutoff",
            "buffer_days",
            "later_credited_lines",
            "later_credited_units",
        ],
    ).to_csv("artifacts/late_credits.csv", index=False)


def snapshot(d, t):
    # Require a settled order, but allow a new purchase to reset recency.
    h = d[(d.InvoiceDate >= t - 180 * DAY) & (d.InvoiceDate < t)]
    h = merchandise(h)
    old = h[h.InvoiceDate < t - 30 * DAY]
    known = purchases(h)
    sales = known[known.InvoiceDate < t - 30 * DAY]
    g = sales.groupby("id")
    x = g.agg(
        orders=("Invoice", "nunique"),
        country=("Country", "last"),
        countries=("Country", "nunique"),
        units=("Quantity", "sum"),
    )
    latest = known.groupby("id").InvoiceDate.max()
    x["days"] = (t - latest.reindex(x.index)).dt.days
    x["sales_gbp"] = sales.groupby("id").amount.sum() / 1000
    x["credits"] = old.groupby("id").credit.sum().reindex(x.index, fill_value=0)
    x["q4"] = int(t.month >= 10)
    # Scenario conversion of 1 GBP to 1.50 USD. Spend is for policy evaluation only.
    recent = h[h.InvoiceDate >= t - 90 * DAY]
    x["spend"] = (
        recent.groupby("id").amount.sum().reindex(x.index, fill_value=0).clip(lower=0)
        * 0.0015
    )
    x["window"] = str(t.date())
    return x.reset_index()


def labeled(d, t):
    x = snapshot(d, t)
    future = purchases(
        merchandise(d[(d.InvoiceDate >= t) & (d.InvoiceDate < t + 90 * DAY)])
    )
    x["churn"] = (~x.id.isin(future.id)).astype(int)
    return x
