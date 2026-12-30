from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_demo(monkeypatch, tmp_path):
    import config

    path = tmp_path / "private.db"
    monkeypatch.setattr(config, "DB_PATH", path)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()
    assert not app.exception
    assert not app.session_state.history
    app.button[1].click().run()
    assert "22.22" in app.session_state.history[-1][1].text
    app.button[2].click().run()
    assert "BAMLH0A0HYM2" in app.session_state.history[-1][1].text
    app.segmented_control[0].set_value("缺数样例").run()
    assert not app.exception and not app.session_state.history and app.warning
    app.button[1].click().run()
    assert "暂停总分" in app.session_state.history[-1][1].text
    app.button[0].click().run()
    assert not app.session_state.history and not path.exists()


def test_presets_follow_dashboard_instead_of_old_chat_dates():
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()
    app.chat_input[0].set_value("2025-03-31 的 VIX").run()
    assert app.session_state.history[-1][1].context.end == "2025-03-31"
    app.button[3].click().run()
    assert app.session_state.history[-1][1].context.end == "2025-06-30"
    app.selectbox[0].select("1 个月").run()
    assert not app.session_state.history
    app.button[1].click().run()
    assert app.session_state.history[-1][1].context.start == "2025-05-31"
    assert not app.exception
