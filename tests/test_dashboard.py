from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_dashboard_flow(live_api, monkeypatch):
    monkeypatch.setenv("SENTINEL_API_URL", live_api)
    monkeypatch.setenv("SENTINEL_DEMO_ORIGIN", live_api)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"dashboard.py"), default_timeout=40).run()
    assert not app.exception
    assert len(app.metric) == 4
    next(b for b in app.button if b.label == "Load demo suite").click().run()
    assert not app.exception
    app.radio[0].set_value("Suite runner").run()
    assert not app.exception
    next(b for b in app.button if b.label == "Run 6 tests").click().run()
    assert not app.exception
    assert any("6/6 passed" in x.value for x in app.subheader)
    app.radio[0].set_value("Run history & reports").run()
    next(b for b in app.button if b.label == "Prepare CSV and JSON exports").click().run()
    assert not app.exception
    app.radio[0].set_value("Test library").run()
    assert not app.exception
    app.radio[0].set_value("Overview").run()
    assert not app.exception
    assert app.metric[0].value == "6"
