"""Read-only reconciliation of the workbook and customer snapshots."""

import hashlib
import json
import altair as alt
import pandas as pd
import streamlit as st
from app.frontend.views import ROOT, draw, header, table

LABELS = {
    "input": "Original invoice lines",
    "sheet overlap": "Cross-sheet matches",
    "anonymous": "Missing customer ID",
    "nonpositive price": "Nonpositive price",
    "invalid quantity": "Invalid quantity",
    "sales": "Sales",
    "credits": "Credits",
}


def reconcile(raw):
    # Integer thousandths preserve the workbook's precision through subtraction.
    retained = raw.loc[["sales", "credits"]].sum()
    gap = raw.loc["input"] - raw.drop(index="input").sum()
    rows = []
    for key, label in LABELS.items():
        if key not in raw.index:
            continue
        status = (
            "Input"
            if key == "input"
            else "Retained" if key in ("sales", "credits") else "Excluded"
        )
        rows.append([label, *raw.loc[key, ["size", "sum"]], status])
    rows.append(["Final retained", retained["size"], retained["sum"], "Total"])
    ledger = pd.DataFrame(rows, columns=["Stage", "Lines", "GBP", "Disposition"])
    ledger.GBP = ledger.GBP / 1000
    ledger["Share of input (%)"] = 100 * ledger.Lines / ledger.Lines.iloc[0]
    return ledger, gap


def fresh(stats):
    files = list(ROOT.glob("*.csv")) + [ROOT / "scores.parquet"]
    return all(path.is_file() for path in files) and stats.get("files") == {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files
    }


def audit_view(scores):
    raw = pd.read_csv(ROOT / "audit.csv", index_col=0)
    ledger, gap = reconcile(raw)
    first, last = ledger.iloc[0], ledger.iloc[-1]
    with st.sidebar:
        st.header("Audit controls")
        count = (
            st.selectbox("Display unit", ["Invoice lines", "Net revenue (GBP)"])
            == "Invoice lines"
        )
        stage = st.selectbox("Highlight stage", ["All stages", *ledger.Stage])
        st.subheader("Revenue reconciliation")
        st.write(f"Original · £{first.GBP:,.2f}")
        st.write(f"Retained · £{last.GBP:,.2f}")
        st.caption(f"Retained share · {last.GBP/first.GBP:.2%}")
        st.caption(
            "Returns are matched by customer, product and price. Original invoice links are unavailable."
        )
    header(
        "Data quality audit",
        "Online Retail II · Two worksheets · Signed revenue in GBP",
        f"{last.Lines:,} retained",
    )
    for i, (col, label, value, note) in enumerate(
        zip(
            st.columns(3),
            ["Original invoice lines", "Final retained", "Retained revenue"],
            [f"{first.Lines:,}", f"{last.Lines:,}", f"£{last.GBP/1e6:.2f}M"],
            [
                "Sales and adjustments",
                f"{last.Lines/first.Lines:.2%} of lines",
                f"{last.GBP/first.GBP:.2%} of net revenue",
            ],
        )
    ):
        with col.container(key=f"kpi-audit-{i}"):
            st.metric(label, value)
            st.caption(note)
    st.subheader("Transaction reconciliation")
    st.caption(
        "Bar lengths show magnitude relative to input. Subtract exclusions once. Sales plus signed credits form the retained total."
    )
    bars = []
    rows = []
    for label, n, gbp, status, pct in ledger.itertuples(index=False, name=None):
        excluded = status == "Excluded"
        value = n if count else gbp
        amount = f"{n:,}" if count else f"£{gbp:,.2f}"
        color = "neg" if excluded or value < 0 else "pos"
        opacity = 1 if stage in ("All stages", label) else 0.5
        width = 100 * abs(value) / (first.Lines if count else first.GBP)
        bars.append(
            f'<div class="barline" style="opacity:{opacity};grid-template-columns:30% 1fr 25%"><span>{label}</span><div class="track"><i class="{color}" style="left:0;width:{width}%"></i></div><strong class="{color}">{amount}</strong></div>'
        )
        rows.append(
            [
                label,
                f"{n:,}",
                f"{pct:.2f}%",
                f"{gbp:,.3f}",
                f'<span class="{color}">{status}</span>',
            ]
        )
    st.markdown(
        '<style>.audit-bars .track:after{display:none}@media(max-width:600px){.audit-bars .barline{grid-template-columns:1fr auto!important}.audit-bars .track{display:none}}</style><div class="panel audit-bars">'
        + "".join(bars)
        + "</div>",
        unsafe_allow_html=True,
    )
    st.subheader("Cleaning & reconciliation ledger")
    table(["Stage", "Lines", "Share of input", "GBP", "Disposition"], rows)
    st.download_button(
        "Download ledger (CSV)",
        ledger.to_csv(index=False, float_format="%.3f"),
        "retention-audit.csv",
        "text/csv",
    )
    st.subheader("Integrity checks")
    checks = [
        ("Unaccounted lines", f"{gap['size']:,}", gap["size"] == 0),
        ("Revenue difference", f"£{gap['sum']/1000:,.3f}", gap["sum"] == 0),
        (
            "Duplicate customer IDs within scored windows",
            str(scores.duplicated(["window", "id"]).sum()),
            not scores.duplicated(["window", "id"]).any(),
        ),
    ]
    path = ROOT / "audit_checks.json"
    stats = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    if stats and fresh(stats):
        replay = stats["replayed"]
        checks.extend(
            [
                (
                    "Missing IDs in retained lines",
                    str(stats["missing"]),
                    stats["missing"] == 0,
                ),
                (
                    "Duplicate customer IDs within all six snapshots",
                    str(stats["duplicates"]),
                    stats["duplicates"] == 0,
                ),
                (
                    "Features reproduced with later rows removed",
                    f"{len(replay)} cutoffs",
                    len(replay) == 6,
                ),
            ]
        )
    else:
        stats = None
        st.warning(
            "Offline checks are missing or out of date. Rebuild with python -m src.audit_snapshot."
        )
    table(
        ["Check", "Result", "Status"],
        [
            [
                name,
                result,
                '<b class="pos">Pass</b>' if ok else '<b class="neg">Review</b>',
            ]
            for name, result, ok in checks
        ],
    )
    if stats:
        st.caption(
            "The offline replay rebuilds features from pre-cutoff transactions only. It compares all six saved snapshots and the four scored cohorts. It does not test model fitting."
        )
        st.subheader("From ledger to model")
        st.write(
            f'{stats["non_product_lines"]:,} lines (£{stats["non_product_gbp"]:,.3f} net) remain in the ledger only. They include postage, manual adjustments, charges, discounts and test items.'
        )
        st.caption(
            "Eligibility requires a surviving merchandise order older than 30 days. More recent orders still reset recency. Counts below exclude customers with no surviving purchase."
        )
        table(
            ["Cutoff", "Eligible", "Recent purchases only · excluded"],
            [
                [w, f"{n:,}", f'{stats["recent_only"][w]:,}']
                for w, n in stats["replayed"].items()
            ],
        )
        returns_view(stats)
    st.subheader("Domain rules")
    latest = scores[scores.window == scores.window.max()]
    segments = pd.read_csv(ROOT / "segments.csv")
    wholesale = segments[
        (segments.window == latest.window.iloc[0])
        & (segments.Group == "Wholesale proxy")
    ].iloc[0]
    st.caption(f"Customer counts refer to {latest.window.iloc[0]}.")
    for col, title, detail in zip(
        st.columns(4),
        [
            "Cancelled invoices",
            "Wholesale buyers",
            "Multiple countries",
            "Q4 seasonality",
        ],
        [
            f"{raw.at['credits','size']:,} credit lines retained across the workbook. Partial returns reduce units.",
            f"{int(wholesale.N)} buyers met the prior 99th percentile for units. They remain in the cohort.",
            f"{(latest.countries>1).sum()} buyers purchased in multiple countries. Each ID is counted once per cutoff.",
            "Only the December cutoff falls in Q4. One cutoff cannot establish a recurring seasonal effect.",
        ],
    ):
        with col.container(border=True):
            st.write(f"**{title}**")
            st.caption(detail)


def returns_view(stats):
    st.subheader("Return matching")
    table(
        [
            "Returned units",
            "Unallocated units",
            "Partially returned sale lines",
            "Median delay",
            "95th percentile",
        ],
        [
            [f"{stats[k]:,}" for k in ("returned", "unmatched", "partial")]
            + [f"{stats[k]:.2f} days" for k in ("median", "p95")]
        ],
    )
    st.caption(
        "Teal bars show delays below 30 days. Each match links a credit to a sale line. A credit can span several lines. Unmatched units have no delay and are excluded from this chart."
    )
    delays = pd.DataFrame(stats["delays"].items(), columns=["Days", "Matches"])
    draw(
        alt.Chart(delays)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X(
                "Days:N",
                sort=None,
                title="Days after purchase · upper endpoint excluded",
                axis=alt.Axis(labelAngle=0),
            ),
            y="Matches:Q",
            color=alt.condition(
                alt.FieldOneOfPredicate(field="Days", oneOf=list(stats["delays"])[:3]),
                alt.value("#118c80"),
                alt.value("#819694"),
            ),
            tooltip=["Days", "Matches"],
        )
    )
    late = delays.Matches.iloc[3:].sum() / delays.Matches.sum()
    st.caption(
        f"The 30-day buffer gives returns time to post, but {late:.1%} of matches arrived at least 30 days after purchase. Later credits cannot change earlier snapshots."
    )
