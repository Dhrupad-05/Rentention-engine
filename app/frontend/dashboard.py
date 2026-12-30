import altair as alt
import pandas as pd
import streamlit as st
from app.backend.results import reliability
from src.policies import compare


def dashboard(scores):
    st.title("Retention planner")
    st.caption(
        "Online Retail II  /  90-day campaigns  /  USD at an assumed $1.50 per £1"
    )
    with st.sidebar:
        st.header("Campaign settings")
        window = st.selectbox(
            "Prediction date", sorted(scores.window.unique(), reverse=True)
        )
        budget = st.slider("Customer cap (%)", 0, 100, 10)
        cost = st.slider("Cost per contact ($)", 0, 100, 15)
        margin = st.slider("Gross margin (%)", 0, 100, 30)
        save = st.slider("Save rate (%)", 0, 100, 25)
        st.caption(
            "Outcomes come from historical orders. The save rate is an assumption."
        )
    x = scores[scores.window == window]
    d, r = compare(x, budget, cost, margin, save)
    best = r.loc[r.Profit.idxmax()]
    a, b, c = st.columns(3)
    a.metric("Eligible customers", f"{len(x):,}")
    b.metric("Observed churn", f"{x.churn.mean():.1%}")
    c.metric("Best simulated profit", f"${max(0,best.Profit):,.0f}")
    st.subheader("Campaign comparison")
    st.caption(
        "Target no one if all policies lose money. ROI is undefined when cost is zero."
    )
    st.dataframe(
        r.style.format(
            {"Profit": "${:,.2f}", "Cost": "${:,.0f}", "ROI": "{:.1%}"}, na_rep="—"
        ),
        hide_index=True,
        use_container_width=True,
    )
    st.subheader("Customer decision")
    customer = st.selectbox(
        "Search by customer ID", d.index, index=int(d.value.argmax())
    )
    row = d.loc[customer]
    a, b, c = st.columns(3)
    a.metric("Churn probability", f"{row.risk:.1%}")
    b.metric("Expected net value", f"${row.value:,.2f}")
    c.metric("Policy C", "Target" if row["C · Value"] else "Skip")
    reason = (
        "Inside the cap"
        if row["C · Value"]
        else ("No positive return" if row.value <= 0 else "Outside the cap")
    )
    st.write(
        f"{reason} · {row.country} · ${row.spend:,.2f} net spend in the last 90 days"
    )
    with st.expander("How reliable are the scores?"):
        table = reliability(x)
        scale = alt.Scale(domain=[0, 1])
        chart = (
            alt.Chart(table)
            .mark_line(point=True)
            .encode(
                x=alt.X("predicted:Q", scale=scale),
                y=alt.Y("observed:Q", scale=scale),
                color="series:N",
                tooltip=["series", "predicted", "observed", "customers"],
            )
        )
        line = (
            alt.Chart(pd.DataFrame({"v": [0, 1]}))
            .mark_line(strokeDash=[5, 5], color="gray")
            .encode(x="v:Q", y="v:Q")
        )
        st.altair_chart(line + chart, use_container_width=True)
        st.caption(
            "Closer to the dashed line means better calibration. Each point groups a 10% probability band."
        )
