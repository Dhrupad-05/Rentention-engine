import pandas as pd
from streamlit.testing.v1 import AppTest


def test_dashboard():
    app = AppTest.from_file("app/main.py", default_timeout=60).run()
    assert not app.exception
    app.slider[0].set_value(0).run()
    assert app.metric[-1].value == "Skip"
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
