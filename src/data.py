"""Audit signed revenue in thousandths of a pound. Keep returns at posting time."""

from pathlib import Path
import numpy as np
import pandas as pd

DATES = pd.date_range("2010-06-01", periods=6, freq="3MS")
DAY = pd.Timedelta(days=1)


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
    assert d.amount.sum() == audit.loc[["sales", "credits"], "sum"].sum()
    return d.sort_values("InvoiceDate", kind="stable"), audit


def purchases(h):
    # No original invoice reference. Suppress potentially returned lines conservatively.
    keys = ["id", "StockCode", "Price"]
    latest = (
        h[h.credit].groupby(keys, sort=False).InvoiceDate.max().rename("last_credit")
    )
    sales = h[~h.credit].join(latest, on=keys)
    return sales[sales.last_credit.isna() | (sales.InvoiceDate > sales.last_credit)]


def snapshot(d, t):
    # Use posted cash flows. Restrict model features to orders aged at least 30 days.
    h = d[(d.InvoiceDate >= t - 180 * DAY) & (d.InvoiceDate < t)]
    old = h[h.InvoiceDate < t - 30 * DAY]
    sales = purchases(h)
    sales = sales[sales.InvoiceDate < t - 30 * DAY]
    g = sales.groupby("id")
    x = g.agg(
        last=("InvoiceDate", "max"),
        orders=("Invoice", "nunique"),
        country=("Country", "last"),
        countries=("Country", "nunique"),
        units=("Quantity", "sum"),
    )
    x["days"] = (t - x.pop("last")).dt.days
    x["sales_gbp"] = sales.groupby("id").amount.sum() / 1000
    x["credits"] = old.groupby("id").credit.sum()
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
    future = purchases(d[(d.InvoiceDate >= t) & (d.InvoiceDate < t + 90 * DAY)])
    x["churn"] = (~x.id.isin(future.id)).astype(int)
    return x
