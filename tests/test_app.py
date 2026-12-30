import pandas as pd
from streamlit.testing.v1 import AppTest


def test_dashboard():
    app = AppTest.from_file("app/main.py", default_timeout=60).run()
    assert not app.exception
    app.slider[0].set_value(0).run()
    assert any("Skip" in m.value for m in app.markdown)
    app.sidebar.selectbox[0].select("2010-12-01").run()
    assert (
        not app.exception
        and app.metric[0].value
        == f"{sum(pd.read_parquet('artifacts/scores.parquet').window=='2010-12-01'):,}"
    )


def test_customer_survives_zero_margin_and_cost():
    app = AppTest.from_file("app/main.py", default_timeout=60).run()
    app.selectbox[0].select_index(2).run()
    selected = app.selectbox[0].value
    for i in (1, 2, 3, 0):
        app.slider[i].set_value(0).run()
        assert not app.exception and app.selectbox[0].value == selected


def test_views_and_theme_preserve_planner():
    app = AppTest.from_file("app/main.py", default_timeout=60).run()
    app.selectbox[0].select_index(2).run()
    selected = app.selectbox[0].value
    app.slider[0].set_value(12).run()
    app.button[0].click().run()
    assert app.session_state.light and not app.warning
    app.sidebar.radio[0].set_value("Model performance").run()
    assert not app.exception and len(app.metric) == 3
    app.sidebar.selectbox[0].select("2010-12-01").run()
    app.checkbox[0].uncheck().run()
    app.checkbox[2].uncheck().run()
    assert not app.exception and not app.metric
    app.checkbox[1].uncheck().run()
    assert app.info
    app.sidebar.radio[0].set_value("Retention planner").run()
    assert not app.exception and app.selectbox[0].value == selected
    assert app.slider[0].value == 12
    assert len(app.expander) == 3 and not app.warning
