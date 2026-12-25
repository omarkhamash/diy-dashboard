"""Run with: python -m pytest"""
import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).parent.parent
APP = str(ROOT / "app.py")


def start():
    app = AppTest.from_file(APP).run()
    assert not app.exception
    return app


def test_every_project_opens():
    app = start()
    for project in json.loads((ROOT / "data.json").read_text(encoding="utf-8")):
        app.selectbox[0].select(project["name"]).run()
        assert not app.exception
        assert len(app.checkbox) == len(project["items"]) + len(project["guide"]) + len(project["safety"])


def test_buying_an_item_lowers_the_total():
    app = start()
    assert app.metric[0].value == "218,60 kr."
    app.checkbox(key="bed-item-1").check().run()
    assert app.metric[0].value == "68,60 kr."
    app.checkbox(key="bed-item-1").uncheck().run()
    assert app.metric[0].value == "218,60 kr."


def test_ticks_do_not_change_the_data_file_or_other_visitors():
    before = (ROOT / "data.json").read_text(encoding="utf-8")
    first = start()
    first.checkbox(key="bed-guide-0").check().run()
    assert (ROOT / "data.json").read_text(encoding="utf-8") == before
    assert start().checkbox(key="bed-guide-0").value is False
