import altair as alt
import pandas as pd
import streamlit as st
from app.frontend.views import (
    header,
    comparison,
    money,
    curves,
    draw,
    model_view,
    explain_customer,
)
from app.backend.results import reliability
from src.policies import compare
from src.benchmarks import benchmarks


def dashboard(scores):
    # Preserve widget state while the other view is mounted.
    for key in (
        "customer_id",
        "date",
        "budget",
        "cost",
        "margin",
        "save",
        "policy",
        "evaluation",
        "logistic",
        "baseline",
        "platt",
    ):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    defaults = dict(
        budget=10, cost=15, margin=30, save=25, logistic=True, baseline=True, platt=True
    )
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)
    page = st.sidebar.radio(
        "View",
        ["Retention planner", "Model performance", "Data quality audit"],
        label_visibility="collapsed",
    )
    if page == "Data quality audit":
        from app.frontend.audit import audit_view

        audit_view(scores)
        return
    if page == "Model performance":
        model_view(scores)
        return
    with st.sidebar:
        st.header("Campaign settings")
        window = st.selectbox(
            "Prediction date", sorted(scores.window.unique(), reverse=True), key="date"
        )
        budget = st.slider("Customer cap (%)", 0, 100, key="budget")
        cost = st.slider("Cost per contact ($)", 0, 100, key="cost")
        margin = st.slider("Gross margin (%)", 0, 100, key="margin")
        save = st.slider("Save rate (%)", 0, 100, key="save")
        st.caption(
            "Outcomes come from historical orders. The save rate is an assumption."
        )
    header(
        "Retention planner",
        "Online Retail II · 90-day campaigns · USD at an assumed $1.50 per £1",
        window,
    )
    x = scores[scores.window == window]
    d, r = compare(x, budget, cost, margin, save)
    rules = benchmarks(x, budget, cost, margin, save)
    a, b, c = st.columns(3)
    a = a.container(key="kpi-count")
    b = b.container(key="kpi-churn")
    a.metric("Eligible customers", f"{len(x):,}")
    b.metric("Observed churn", f"{x.churn.mean():.1%}")
    a.caption(f"Cap · {len(x)*budget//100:,} customers")
    b.caption("90-day window")
    with c.container(key="profit"):
        st.metric("Policy C · Forecast net", money(rules["C forecast"]))
        st.caption(f'Simulated net · {money(rules["C simulated"])}')
    st.subheader("Campaign comparison")
    st.caption(
        "Forecast uses estimated risk. Simulation uses observed churn after the list is fixed. ROI is undefined at zero cost."
    )
    comparison(r, d)
    if not d["C · Value"].any():
        st.info("Policy C recommends no contacts at these settings.")
    with st.expander("How do simpler rules compare?"):
        st.write(
            f'Zero spend in the past 90 days · A {rules["A zero spend"]:,} of {rules["Cap"]:,} · B {rules["B zero spend"]:,} of {rules["Cap"]:,}'
        )
        st.caption(
            "Both rules fill the cap even when the spend proxy gives no recoverable margin. This can undervalue dormant customers."
        )
        st.write(f'Highest spend · Simulated net {money(rules["Spend only"])}')
        st.write(
            f'Policy C using recency probabilities · Simulated net {money(rules["Recency EV"])}'
        )
        st.write(
            f'Policy C without its five largest positive contributions · {money(rules["C without top five"])}'
        )
        st.caption(
            "This hindsight stress test removes up to five positive net contributions without replacing contacts. No outcomes enter the ranking."
        )
    st.subheader("Customer decision")
    with st.container(key="profile"):
        if st.session_state.get("customer_id") not in d.index:
            st.session_state["customer_id"] = int(d.value.idxmax())
        left, right = st.columns([2, 1], vertical_alignment="center")
        customer = left.selectbox("Search by customer ID", d.index, key="customer_id")
        row = d.loc[customer]
        target = row["C · Value"]
        reason = (
            "Inside the cap"
            if target
            else ("No positive return" if row.value <= 0 else "Outside the cap")
        )
        right.markdown(
            f'<span class="tag">Policy C · {"Target" if target else "Skip"}</span> &nbsp; {reason}',
            unsafe_allow_html=True,
        )
        st.divider()
        a, b, c, e = st.columns(4)
        a.metric("Churn probability", f"{row.risk:.1%}")
        a.progress(float(row.risk))
        b.metric("Expected net value", money(row.value))
        b.caption("After contact cost")
        c.metric("Previous 90-day spend", money(row.spend))
        c.caption("USD · $1.50 / £1")
        e.metric("Customer country", row.country)
        e.caption(f"{int(row.orders)} orders older than 30 days")
        explain_customer(row)
    with st.expander("How reliable are the scores?"):
        curves(reliability(x))
        st.caption(
            "Closer to the dashed line means better calibration. Each point groups a 10% probability band."
        )
    with st.expander("When does the campaign break even?"):
        st.caption(
            "Fixed contact list at the current settings. Cells show simulated profit in dollars. Blue is profitable."
        )
        st.session_state.setdefault("policy", r.Policy.iloc[2])
        policy = st.radio(
            "Contact list", r.Policy.tolist(), horizontal=True, key="policy"
        )
        contacts = d[d[policy]]
        exposure = (contacts.churn * contacts.spend).sum()
        paid = cost * len(contacts)
        cells = pd.DataFrame(
            [
                (s, m, exposure * s * m / 10000 - paid)
                for s in sorted(set(range(0, 101, 10)) | {save})
                for m in sorted(set(range(0, 101, 10)) | {margin})
            ],
            columns=["Save rate (%)", "Margin (%)", "Profit"],
        )
        extent = max(1, float(cells.Profit.abs().max()))
        heat = (
            alt.Chart(cells)
            .mark_rect()
            .encode(
                x=alt.X(
                    "Save rate (%):O", sort="ascending", axis=alt.Axis(labelAngle=0)
                ),
                y=alt.Y("Margin (%):O", sort="descending"),
                color=alt.Color(
                    "Profit:Q",
                    title="Net USD",
                    scale=alt.Scale(scheme="redblue", domain=[-extent, extent]),
                ),
                tooltip=[
                    "Save rate (%):O",
                    "Margin (%):O",
                    alt.Tooltip("Profit:Q", format="$,.2f"),
                ],
            )
        )
        labels = heat.mark_text(fontSize=10).encode(
            text=alt.Text("Profit:Q", format=".2s"),
            color=alt.condition(
                alt.expr.abs(alt.datum.Profit) > extent * 0.55,
                alt.value("white"),
                alt.value("#15221d"),
            ),
        )
        draw(heat + labels)
        st.caption(
            "k = thousand USD. Hover for exact figures. A required rate above 100% is infeasible."
        )
        if exposure * margin:
            st.write(
                f"Break-even save rate at {margin}% margin is {paid/(exposure*margin/100):.1%}."
            )
        else:
            st.write("No recoverable margin on this list.")
    with st.expander("Model results and uncertainty"):
        from pathlib import Path

        root = Path(__file__).resolve().parents[2] / "artifacts"
        for filename, label in [
            ("performance", "Out-of-time scores · AP summarizes PR-AUC"),
            ("intervals", "95% profit intervals · default assumptions only"),
            ("segments", "Customer slices · wholesale proxy uses historical p99 units"),
            (
                "calibration",
                "Platt experiment · ECE before and after on a separate frozen model",
            ),
        ]:
            table = pd.read_csv(root / (filename + ".csv"))
            st.write(label)
            st.dataframe(
                table[table.window == window]
                .drop(columns="window")
                .rename(
                    columns={
                        "N": "Customers",
                        "AP": "Average precision",
                        "Before": "Frozen ECE",
                        "After": "Platt ECE",
                        "deployed_ECE": "Production ECE",
                        "lower": "Lower 95%",
                        "upper": "Upper 95%",
                        "Brier_before": "Frozen Brier",
                        "Brier_after": "Platt Brier",
                    }
                )
                .replace({"risk": "Logistic", "baseline": "Recency"}),
                hide_index=True,
                use_container_width=True,
            )
