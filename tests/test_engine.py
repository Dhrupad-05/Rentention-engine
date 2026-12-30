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
