"""Run with: python -m pytest"""
import base64
import json
import sys
import zlib
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import anthropic
import httpx2
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from ai import MODEL, AIError, Project, make_project  # noqa: E402
from pictures import back_to_front, boxes, guide_pictures  # noqa: E402
from saved import pack, unpack  # noqa: E402

APP = str(ROOT / "app.py")


def can_ask(app):
    return any(area.label == "What do you want to make?" for area in app.text_area)


def start():
    app = AppTest.from_file(APP, default_timeout=20).run()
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
    assert app.metric[0].value == "DKK 218.60"
    app.checkbox(key="bed-item-1").check().run()
    assert app.metric[0].value == "DKK 68.60"
    app.checkbox(key="bed-item-1").uncheck().run()
    assert app.metric[0].value == "DKK 218.60"


def test_ticks_do_not_change_the_data_file_or_other_visitors():
    before = (ROOT / "data.json").read_text(encoding="utf-8")
    first = start()
    first.checkbox(key="bed-guide-0").check().run()
    assert (ROOT / "data.json").read_text(encoding="utf-8") == before
    assert start().checkbox(key="bed-guide-0").value is False


# --- AI projects. These tests never call the real AI ---
SECRETS = {"ANTHROPIC_API_KEY": "test-key", "AI_PASSWORD": "test-password"}


def table(name="Table"):
    item = {"name": "Pine board", "unit": "2 m board", "quantity": 3, "price": 100, "store": "Silvan", "note": ""}
    size = {"y": 0, "width": 45, "depth": 600, "round": False}
    parts = [
        {"id": "a", "name": "Leg", "x": 0, "z": 0, "height": 700, **size},
        {"id": "b", "name": "Leg", "x": 955, "z": 0, "height": 700, **size},
        {"id": "c", "name": "Top", "x": 0, "z": 700, "height": 28, **size, "width": 1000},
    ]
    pictures = [{"action": "work", "parts": ["a", "b", "c"]}, {"action": "join", "parts": ["a", "b", "c"]}]
    return Project(
        parts=parts, pictures=pictures,
        possible=True, message="", name=name, description="A small table", warning="", difficulty="Easy", hours=4,
        tools=["Saw"], items=[item], cut_list=["4 legs, 45 × 45 × 720 mm"], guide=["Cut", "Join"], safety=["Clamp"],
    )


def start_unlocked():
    app = AppTest.from_file(APP, default_timeout=20)
    app.secrets.update(SECRETS)
    app.run()
    app.text_input[0].input("test-password")
    app.button[0].click().run()
    assert not app.exception
    return app


def make_table(app):
    with patch("ai.make_project", return_value=table()):
        app.text_area[0].input("I want to make a table")
        app.button[0].click().run()
    assert not app.exception
    return app


def test_ai_is_off_without_secrets_and_locked_without_password():
    assert not can_ask(start())
    app = AppTest.from_file(APP, default_timeout=20)
    app.secrets.update(SECRETS)
    app.run()
    assert not can_ask(app)
    app.text_input[0].input("wrong")
    app.button[0].click().run()
    assert app.error and not can_ask(app)


def test_ai_project_opens_and_survives_a_reload():
    app = make_table(start_unlocked())
    assert app.selectbox[0].value == "Table"
    assert app.metric[0].value == "DKK 300.00"
    address = dict(app.query_params)

    later = AppTest.from_file(APP, default_timeout=20)
    later.secrets.update(SECRETS)
    for key, value in address.items():
        later.query_params[key] = value
    later.run()
    assert not later.exception
    assert later.selectbox[0].value == "Table"


def test_ai_project_can_be_changed_and_deleted():
    app = make_table(start_unlocked())
    with patch("ai.make_project", return_value=table("Long table")) as ask:
        next(t for t in app.text_input if "change this project" in t.label).input("Longer")
        next(b for b in app.button if b.label == "Ask for the change").click().run()
    assert ask.call_args.args[2].name == "Table"
    assert app.selectbox[0].value == "Long table"
    assert "Table" not in app.selectbox[0].options
    next(b for b in app.button if b.label == "Delete project").click().run()
    assert not app.exception
    assert "Long table" not in app.selectbox[0].options


def test_ai_error_is_shown():
    app = start_unlocked()
    with patch("ai.make_project", side_effect=AIError("Try again")):
        app.text_area[0].input("A table")
        app.button[0].click().run()
    assert app.error[0].value == "Try again"


def test_damaged_address_is_ignored():
    packed = pack("ai123", table())
    assert unpack(packed) == ("ai123", table())
    for text in ["", "ai123.", "ai123.%%%", packed[:-9], "bed" + packed]:
        assert unpack(text) is None


def test_projects_saved_before_pictures_still_open():
    old = table().model_dump_json(exclude={"parts", "pictures"})
    data = base64.urlsafe_b64encode(zlib.compress(old.encode())).decode().rstrip("=")
    _, project = unpack(f"ai123.{data}")
    assert project.name == "Table" and project.parts == []


def test_each_guide_step_gets_a_picture():
    project = table().model_dump()
    loose, joined = guide_pictures(project)
    assert loose[1] == joined[1] == ["A: 2 × Leg, 45 × 600 × 700 mm", "B: 1 × Top, 28 × 600 × 1000 mm"]
    for drawing, _ in (loose, joined):
        ElementTree.fromstring(drawing)
    assert back_to_front(boxes(project["parts"]))[-1].id == "c"


def test_every_project_in_the_file_has_a_picture_for_each_step():
    for project in json.loads((ROOT / "data.json").read_text(encoding="utf-8")):
        assert all(guide_pictures(project))


def test_strange_pictures_do_not_break_the_guide():
    project = table().model_dump()
    project["pictures"] = [{"action": "join", "parts": ["nothing"]}]
    assert guide_pictures(project) == [None, None]
    project["parts"][0]["width"] = 0
    assert len(boxes(project["parts"])) == 2


def as_stream(answer):
    """The message, sent in pieces like the real service does."""
    start = {**answer, "content": [], "stop_reason": None}
    events = [{"type": "message_start", "message": start}]
    for index, block in enumerate(answer["content"]):
        events += [
            {"type": "content_block_start", "index": index, "content_block": {"type": "text", "text": ""}},
            {"type": "content_block_delta", "index": index, "delta": {"type": "text_delta", "text": block["text"]}},
            {"type": "content_block_stop", "index": index},
        ]
    events += [
        {"type": "message_delta", "delta": {"stop_reason": answer["stop_reason"], "stop_sequence": None},
         "usage": {"output_tokens": 1}},
        {"type": "message_stop"},
    ]
    return "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events)


def fake_client(*answers):
    """The real SDK, but the network gives these answers instead, and repeats the last one."""
    seen = []

    def reply(request):
        seen.append(json.loads(request.content))
        answer = answers[min(len(seen), len(answers)) - 1]
        return httpx2.Response(200, text=as_stream(answer), headers={"content-type": "text/event-stream"})

    http = httpx2.Client(transport=httpx2.MockTransport(reply))
    client = anthropic.Anthropic(api_key="test-key", http_client=http)
    return patch("ai.anthropic.Anthropic", return_value=client), seen


def message(text, stop_reason="end_turn"):
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": MODEL, "stop_reason": stop_reason,
        "stop_sequence": None, "content": [{"type": "text", "text": text}] if text else [],
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


def test_make_project_reads_the_answer():
    fake, seen = fake_client(message(table().model_dump_json()))
    with fake:
        assert make_project("test-key", "a table") == table()
    assert seen[0]["model"] == MODEL
    assert seen[0]["output_config"]["format"]["type"] == "json_schema"


@pytest.mark.parametrize("answer, text, requests", [
    (message("", "refusal"), "will not help", 1),
    (message('{"possible": tr', "max_tokens"), "too big", 1),
    (message(table().model_copy(update={"possible": False, "message": "No"}).model_dump_json()), "No", 1),
    (message('{"possible": tr', "schema_enforcement_failed"), "could not be read", 2),
    (message('{"possible": true}'), "could not be read", 2),
])
def test_make_project_turns_bad_answers_into_errors(answer, text, requests):
    fake, seen = fake_client(answer)
    with fake, pytest.raises(AIError, match=text):
        make_project("test-key", "a table")
    assert len(seen) == requests


def test_make_project_tries_once_more_when_the_format_is_wrong():
    fake, seen = fake_client(message("", "schema_enforcement_failed"), message(table().model_dump_json()))
    with fake:
        assert make_project("test-key", "a table") == table()
    assert len(seen) == 2


def test_there_is_room_for_a_big_project():
    fake, seen = fake_client(message(table().model_dump_json()))
    with fake:
        make_project("test-key", "a bunk bed with stairs and a slide")
    assert seen[0]["max_tokens"] >= 64000 and seen[0]["stream"] is True


def test_the_number_of_items_left_counts_down():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    app.query_params["project"] = "bed"
    app.run()

    def shown():
        return [caption.value for caption in app.caption]

    assert "3 items left" in shown()
    app.checkbox(key="bed-item-0").check().run()
    app.checkbox(key="bed-item-1").check().run()
    assert "1 item left" in shown()
    app.checkbox(key="bed-item-2").check().run()
    assert "All bought" in shown() and app.metric[0].value == "DKK 0.00"


def test_a_connection_that_drops_halfway_gives_a_clear_error():
    class Broken(httpx2.SyncByteStream):
        def __iter__(self):
            yield as_stream(message("half")).split("event: content_block_stop")[0].encode()
            raise httpx2.ReadError("gone")

    transport = httpx2.MockTransport(
        lambda request: httpx2.Response(200, stream=Broken(), headers={"content-type": "text/event-stream"})
    )
    client = anthropic.Anthropic(api_key="test-key", http_client=httpx2.Client(transport=transport), max_retries=0)
    with patch("ai.anthropic.Anthropic", return_value=client), pytest.raises(AIError, match="Could not reach"):
        make_project("test-key", "a table")
