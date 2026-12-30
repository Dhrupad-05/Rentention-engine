from html import escape
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2] / "artifacts"
ALL = "All 4 windows (mean)"


def switch():
    st.session_state.light = not st.session_state.get("light", False)


def header(title, subtitle, stamp):
    light = st.session_state.get("light", False)
    css = Path(__file__).with_name("style.css").read_text()
    st.markdown(
        f'<style>{css}</style><span class="{"lightmode" if light else "darkmode"}"></span>',
        unsafe_allow_html=True,
    )
    with st.container(key="heading"):
        a, b = st.columns([8, 1], vertical_alignment="center")
        a.title(title)
        b.button(
            "☾" if light else "☀",
            help="Use dark theme" if light else "Use light theme",
            on_click=switch,
        )
    st.markdown(
        f'<span class="date">{stamp}</span> &nbsp; <span class="note">{subtitle}</span>',
        unsafe_allow_html=True,
    )


def table(headers, rows):
    heads = "".join(f"<th>{escape(str(h))}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows
    )
    st.markdown(
        f'<div class="gridtable" tabindex="0"><table><thead><tr>{heads}</tr></thead><tbody>{body}</tbody></table></div>',
        unsafe_allow_html=True,
    )


def money(n):
    return f"-${abs(n):,.2f}" if n < 0 else f"${n:,.2f}"


def comparison(r, d):
    peak = max(1e-9, r.Profit.abs().max())
    bars = []
    rows = []
    for p in r.itertuples():
        color = "neg" if p.Profit < 0 else "pos"
        width = 50 * abs(p.Profit) / peak
        left = 50 - width if p.Profit < 0 else 50
        bars.append(
            f'<div class="barline"><span>{p.Policy}</span><div class="track"><i class="{color}" style="left:{left}%;width:{width}%"></i></div><strong class="{color}">{money(p.Profit)}</strong></div>'
        )
        roi = "—" if pd.isna(p.ROI) else f"{p.ROI:.1%}"
        rows.append(
            [
                p.Policy,
                f"{p.Contacts:,}",
                money(p.Cost),
                money(d.loc[d[p.Policy], "value"].sum()),
                f'<b class="{color}">{money(p.Profit)}</b>',
                f'<b class="{color}">{roi}</b>',
            ]
        )
    st.markdown(
        '<div class="panel"><b>Simulated net profit by policy</b> <span class="note"> · Zero at center</span>'
        + "".join(bars)
        + "</div>",
        unsafe_allow_html=True,
    )
    table(
        [
            "Policy",
            "Contacts",
            "Cost",
            "Forecast net",
            "Simulated net",
            "Simulated ROI",
        ],
        rows,
    )


def draw(chart):
    light = st.session_state.get("light", False)
    ink = "#28443c" if light else "#cfddd9"
    chart = (
        chart.properties(height=275, background="transparent")
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=ink, titleColor=ink, gridColor="#536760", gridOpacity=0.22
        )
        .configure_legend(labelColor=ink, titleColor=ink, orient="top", columns=1)
    )
    st.altair_chart(chart, use_container_width=True, theme=None)


def curves(data):
    light = st.session_state.get("light", False)
    palette = {
        "Logistic": "#007568" if light else "#70d8c7",
        "Recency": "#667771" if light else "#becbc6",
        "Platt": "#b64925" if light else "#ffad8b",
        "Frozen": "#7851b5" if light else "#cfb3ff",
    }
    names = data.series.unique().tolist()
    scale = alt.Scale(domain=[0, 1])
    line = (
        alt.Chart(pd.DataFrame({"v": [0, 1]}))
        .mark_line(color="#85928f", strokeDash=[4, 4])
        .encode(x="v:Q", y="v:Q")
    )
    chart = (
        alt.Chart(data)
        .mark_line(point=True)
        .encode(
            x=alt.X(
                "predicted:Q",
                title="Predicted churn",
                scale=scale,
                axis=alt.Axis(format=".0%"),
            ),
            y=alt.Y(
                "observed:Q",
                title="Observed churn",
                scale=scale,
                axis=alt.Axis(format=".0%"),
            ),
            color=alt.Color(
                "series:N",
                title=None,
                scale=alt.Scale(domain=names, range=[palette[n] for n in names]),
            ),
            tooltip=[
                "series",
                alt.Tooltip("predicted:Q", format=".1%"),
                alt.Tooltip("observed:Q", format=".1%"),
                "customers",
            ],
        )
    )
    draw(chart + line)


def model_view(scores):
    perf = pd.read_csv(ROOT / "performance.csv")
    cal = pd.read_csv(ROOT / "calibration.csv").set_index("window")
    dates = sorted(scores.window.unique(), reverse=True)
    with st.sidebar:
        st.header("Evaluation settings")
        window = st.selectbox("Evaluation window", [ALL, *dates], key="evaluation")
        st.write("Models in view")
        logistic = st.checkbox("Logistic regression (L2)", key="logistic")
        platt = st.checkbox("Platt calibration (experiment)", key="platt")
        base = st.checkbox("Recency baseline", key="baseline")
        st.caption(
            "180-day history · Eligibility requires an order older than 30 days. Recency includes recent orders. Forecast horizon is 90 days. Later credits cannot change earlier scores."
        )
        st.caption(
            "Credit matching is approximate. The workbook lacks original invoice references."
        )
    header(
        "Model performance",
        "Out-of-time evaluation · 90-day churn · L2 logistic regression vs. recency",
        "4 windows" if window == ALL else window,
    )
    focus = dates[0] if window == ALL else window
    active = [m for m, on in [("risk", logistic), ("baseline", base)] if on]
    if not active and not platt:
        st.info("Select a model in Evaluation settings to view its results.")
        return
    view = perf if window == ALL else perf[perf.window == window]
    if active:
        avg = view.groupby("Model")[["ROC AUC", "AP", "Brier"]].mean()
        for column, key, label in zip(
            st.columns(3), avg.columns, ["ROC-AUC", "Average precision", "Brier score"]
        ):
            column = column.container(key=f"kpi-{key.replace(' ','-')}")
            column.metric(label, f"{avg.loc[active[0],key]:.3f}")
            hint = "Lower is better" if key == "Brier" else "Higher is better"
            if len(active) == 2:
                hint += f' · Base {avg.loc["baseline",key]:.3f}'
            column.caption(hint)
        st.caption(
            ("Logistic regression" if logistic else "Recency baseline")
            + (
                " · Unweighted mean across four windows"
                if window == ALL
                else " · Selected window"
            )
        )
    a, b = st.columns(2) if active else (None, st.container())
    if active:
        with a:
            st.subheader("ROC-AUC & Brier")
            st.caption("All windows · solid ROC-AUC, dashed Brier")
            long = perf[perf.Model.isin(active)].melt(
                id_vars=["window", "Model"], value_vars=["ROC AUC", "Brier"]
            )
            long["Model"] = long.Model.map({"risk": "Logistic", "baseline": "Recency"})
            long["month"] = long.window.str[:7]
            draw(
                alt.Chart(long)
                .mark_line(point=True)
                .encode(
                    x=alt.X("month:O", title=None, axis=alt.Axis(labelAngle=-25)),
                    y=alt.Y("value:Q", title=None, scale=alt.Scale(domain=[0, 1])),
                    color=alt.Color(
                        "Model:N",
                        title=None,
                        scale=alt.Scale(
                            domain=["Logistic", "Recency"], range=["#159c8b", "#899994"]
                        ),
                        legend=alt.Legend(values=long.Model.unique().tolist()),
                    ),
                    strokeDash=alt.StrokeDash(
                        "variable:N",
                        scale=alt.Scale(
                            domain=["ROC AUC", "Brier"], range=[[1, 0], [5, 4]]
                        ),
                        legend=None,
                    ),
                    tooltip=["window", "Model", "variable", "value"],
                )
            )
    with b:
        st.subheader("Calibration curves")
        st.caption(f"{focus} · Dashed diagonal indicates perfect calibration.")
        from app.backend.results import reliability

        curves_data = reliability(scores[scores.window == focus])
        curves_data = curves_data[
            curves_data.series.isin(
                [{"risk": "Logistic", "baseline": "Recency"}[m] for m in active]
            )
        ]
        if platt:
            extra = pd.read_csv(ROOT / "reliability.csv")
            extra = extra[
                (extra.window == focus) & extra.model.isin(["frozen", "platt"])
            ].rename(columns={"n": "customers"})
            extra["series"] = extra.model.str.title()
            curves_data = pd.concat([curves_data, extra], ignore_index=True)
        curves(curves_data)
    st.subheader("Window-by-window evaluation")
    if active:
        results = view[view.Model.isin(active)].sort_values(
            ["window", "Model"], ascending=[True, False]
        )
        table(
            ["Window", "Eligible", "Model", "ROC-AUC", "AP", "Brier"],
            [
                [
                    z.window,
                    f"{z.N:,}",
                    "Logistic" if z.Model == "risk" else "Recency",
                    f'{z["ROC AUC"]:.3f}',
                    f"{z.AP:.3f}",
                    f"{z.Brier:.3f}",
                ]
                for _, z in results.iterrows()
            ],
        )
    if platt:
        st.subheader("Platt calibration experiment")
        st.caption(
            "Platt scaling uses a separate frozen model. Lower expected calibration error (ECE) is better. The planner uses the original logistic probabilities."
        )
        rows = []
        for w in sorted(view.window.unique()):
            c = cal.loc[w]
            change = "Unchanged"
            if c.After < c.Before:
                change = '<span class="pos">Improved</span>'
            elif c.After > c.Before:
                change = '<span class="neg">Worsened</span>'
            rows.append([w, f"{c.Before:.4f}", f"{c.After:.4f}", change])
        table(["Window", "Frozen ECE", "Platt ECE", "Change"], rows)
    st.subheader("Production model features")
    st.markdown(
        '<div class="features">'
        + "".join(
            f"<span>{f}</span>"
            for f in [
                "Customer recency",
                "Historical orders",
                "Historical sales",
                "Credit frequency",
                "Units purchased",
                "Distinct countries",
                "Q4 at cutoff",
            ]
        )
        + "</div>",
        unsafe_allow_html=True,
    )


def explain_customer(row):
    labels = {
        "days": "Days since purchase",
        "orders": "Orders",
        "sales_gbp": "Sales",
        "credits": "Credits",
        "units": "Units",
        "countries": "Countries",
        "q4": "Q4 at cutoff",
    }
    contributions = pd.DataFrame(
        [(label, float(row["shap_" + key])) for key, label in labels.items()],
        columns=["Feature", "Contribution"],
    )
    with st.expander("Why this churn score?"):
        st.caption(
            f"Customer {int(row.name)} · Last purchase {int(row.days)} days ago · Training baseline {row.base_log_odds:+.3f} log-odds"
        )
        draw(
            alt.Chart(contributions)
            .mark_bar()
            .encode(
                y=alt.Y("Feature:N", sort="-x", title=None),
                x=alt.X("Contribution:Q", title="SHAP contribution to churn log-odds"),
                color=alt.condition(
                    alt.datum.Contribution > 0,
                    alt.value("#d07050"),
                    alt.value("#148d81"),
                ),
                tooltip=["Feature", alt.Tooltip("Contribution:Q", format="+.4f")],
            )
        )
        st.caption(
            "Positive values raise predicted risk. Negative values lower it. Add all seven to the baseline and apply the logistic function to recover the probability. Related features can share credit. These contributions cannot tell us whether an offer will work."
        )
