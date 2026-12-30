import json
import pandas as pd
from streamlit.testing.v1 import AppTest
from app.frontend import audit


def test_reconciliation_keeps_signed_credits_and_detects_small_errors():
    raw = pd.read_csv(audit.ROOT / "audit.csv", index_col=0)
    ledger, gap = audit.reconcile(raw)
    assert gap.eq(0).all()
    assert ledger.iloc[-1].Lines == 809491
    assert ledger.iloc[-1].GBP == 16343669.038
    assert ledger.loc[ledger.Stage == "Credits", "GBP"].item() < 0
    raw.loc["anonymous"] += 1
    assert audit.reconcile(raw)[1].eq(-1).all()


def test_checks_match_scored_windows():
    stats = json.loads((audit.ROOT / "audit_checks.json").read_text(encoding="utf-8"))
    assert audit.fresh(stats)
    scores = pd.read_parquet(audit.ROOT / "scores.parquet")
    for window, n in scores.groupby("window").size().items():
        assert stats["replayed"][window] == n
    stats["files"]["audit.csv"] = "stale"
    assert not audit.fresh(stats)


def test_audit_controls_and_navigation():
    app = AppTest.from_file("app/main.py", default_timeout=60).run()
    app.selectbox[0].select_index(2).run()
    customer = app.selectbox[0].value
    app.sidebar.radio[0].set_value("Data quality audit").run()
    assert not app.exception and not app.warning
    assert app.metric[1].value == "809,491"
    assert len(app.get("download_button")) == 1
    app.sidebar.selectbox[0].select("Net revenue (GBP)").run()
    app.sidebar.selectbox[1].select("Credits").run()
    assert any("£-1,087,882.14" in m.value for m in app.markdown)
    app.button[0].click().run()
    assert app.session_state.light and not app.exception
    app.sidebar.radio[0].set_value("Model performance").run()
    assert len(app.metric) == 3 and not app.exception
    app.sidebar.radio[0].set_value("Retention planner").run()
    assert not app.exception and app.selectbox[0].value == customer


def test_stale_audit_suppresses_offline_results(monkeypatch):
    monkeypatch.setattr(audit, "fresh", lambda stats: False)
    app = AppTest.from_file("app/main.py", default_timeout=60).run()
    app.sidebar.radio[0].set_value("Data quality audit").run()
    assert not app.exception and app.warning
    assert "Return matching" not in [h.value for h in app.subheader]
