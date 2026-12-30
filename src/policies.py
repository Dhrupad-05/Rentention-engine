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


def benchmarks(data, budget=10, cost=15, margin=30, save=25):
    """Same cap and economics. Hold selections fixed when stressing large wins."""
    args = budget, cost, margin, save
    d, policies = compare(data, *args)
    _, rule = compare(data.assign(risk=data.baseline), *args)
    cap = len(d) * budget // 100
    payoff = d.spend * d.churn * (margin / 100) * (save / 100) - cost
    high_spend = d.spend.nlargest(cap).index
    selected = d["C · Value"]
    gains = payoff[selected]
    return {
        "A zero spend": int((d["A · Recency"] & d.spend.eq(0)).sum()),
        "B zero spend": int((d["B · Risk"] & d.spend.eq(0)).sum()),
        "Cap": cap,
        "Spend only": payoff.loc[high_spend].sum(),
        "Recency EV": rule.iloc[2].Profit,
        "C forecast": d.loc[selected, "value"].sum(),
        "C simulated": policies.iloc[2].Profit,
        "C without top five": gains.sum() - gains[gains > 0].nlargest(5).sum(),
    }
