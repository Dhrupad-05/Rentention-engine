from streamlit.testing.v1 import AppTest


def test_dashboard():
    app = AppTest.from_file("app/main.py", default_timeout=60).run()
    assert not app.exception
    app.slider[0].set_value(0).run()
    assert app.metric[-1].value == "Skip"
    app.sidebar.selectbox[0].select("2010-12-01").run()
    assert not app.exception and app.metric[0].value == "2,979"
