"""Campaign comparisons independent of Streamlit session state."""

from src.policies import compare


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
