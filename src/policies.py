"""Use only information available at selection time to rank customers."""

import numpy as np
import pandas as pd


def compare(data, budget=10, cost=15, margin=30, save=25):
    cap = len(data) * budget // 100
    d = data.set_index("id").sort_index().copy()
    benefit = d.spend * (margin / 100) * (save / 100)
    d["value"] = d.risk * benefit - cost
    rows = []
    for name, key in [
        ("A · Recency", "days"),
        ("B · Risk", "risk"),
        ("C · Value", "value"),
    ]:
        rank = d[key]
        if key == "value":
            rank = rank[rank > 0]
        picked = rank.nlargest(cap).index
        d[name] = d.index.isin(picked)
        paid = cost * len(picked)
        profit = (benefit.loc[picked] * d.loc[picked, "churn"]).sum() - paid
        rows.append(
            [name, len(picked), paid, profit, profit / paid if paid else np.nan]
        )
    return d, pd.DataFrame(
        rows, columns=["Policy", "Contacts", "Cost", "Profit", "ROI"]
    )
