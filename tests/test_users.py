"""Run with: python -m pytest"""
import base64
import json
import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from accounts import Accounts  # noqa: E402
from fake_supabase import FakeSupabase  # noqa: E402

OWNER = "owner@example.com"


@pytest.fixture
def server():
    fake = FakeSupabase()
    with patch("accounts.requests.request", fake.request), patch("remember.stored", lambda: ""):
        yield fake


def visit(address=None):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    app.secrets.update({"SUPABASE_URL": "https://x.test/", "SUPABASE_KEY": "public-key", "OWNER_EMAIL": OWNER})
    for key, value in (address or {}).items():
        app.query_params[key] = value
    app.run()
    assert not app.exception
    return app


def button(app, label):
    return next(b for b in app.button if b.label == label)


def create(email, address=None, password="long-password"):
    app = visit(address)
    app.text_input[2].input(email)
    app.text_input[3].input(password)
    button(app, "Create user").click().run()
    assert not app.exception
    return app


def log_in(email, password="long-password"):
    app = visit()
    app.text_input[0].input(email)
    app.text_input[1].input(password)
    button(app, "Log in").click().run()
    assert not app.exception
    return app


def add_project(app, name):
    app.text_input[0].input(name)
    app.text_area[0].input("Cut\nJoin")
    button(app, "Save project").click().run()
    assert not app.exception


def test_nothing_is_shown_before_login(server):
    app = visit()
    assert not app.selectbox and not app.checkbox


def test_owner_sees_the_file_projects_and_ticks_are_saved(server):
    app = create(OWNER)
    app.checkbox(key="bed-guide-0").check().run()
    assert log_in(OWNER).checkbox(key="bed-guide-0").value is True


def test_users_only_see_their_own_projects(server):
    create(OWNER)
    first = create("first@example.com")
    assert not first.selectbox
    add_project(first, "Secret shelf")
    assert first.selectbox[0].options == ["Secret shelf"]
    assert first.text_input[0].value == ""  # The form is empty again.
    assert not create("second@example.com").selectbox
    assert log_in("first@example.com").selectbox[0].options == ["Secret shelf"]
    assert "Secret shelf" not in log_in(OWNER).selectbox[0].options


def test_wrong_password_short_password_and_taken_email(server):
    create(OWNER)
    assert log_in(OWNER, "wrong-password").error[0].value == "Wrong email or password."
    assert "at least 8" in create("new@example.com", password="short").error[0].value
    assert "already a user" in create(OWNER).error[0].value


def test_log_out_hides_everything(server):
    app = create(OWNER)
    button(app, "Log out").click().run()
    assert not app.exception and not app.selectbox and not app.checkbox


def test_new_user_keeps_ticks_from_the_address_but_an_old_user_does_not(server):
    assert create(OWNER, {"done": ["bed-guide-1"]}).checkbox(key="bed-guide-1").value is True
    app = visit({"done": ["bed-guide-2"]})
    app.text_input[0].input(OWNER)
    app.text_input[1].input("long-password")
    button(app, "Log in").click().run()
    assert app.checkbox(key="bed-guide-1").value is True
    assert app.checkbox(key="bed-guide-2").value is False


def test_a_failed_save_is_shown(server):
    app = create(OWNER)
    server.down = True
    app.checkbox(key="bed-guide-0").check().run()
    assert not app.exception
    assert "not saved" in app.warning[0].value


def test_an_old_login_is_renewed(server):
    accounts = Accounts("https://x.test", "public-key")
    session = accounts.sign_up("a@example.com", "long-password")
    session["ends"] = 0
    accounts.save(session, ["x"], {})
    assert session["ends"] > 0
    assert accounts.load(session) == (["x"], {})


def saved_login(who, **changes):
    """What the browser has saved after a login."""
    proof = {"token": f"token-{who}", "refresh": f"refresh-{who}", "ends": time.time() + 3600, **changes}
    return patch("remember.stored", lambda: base64.urlsafe_b64encode(json.dumps(proof).encode()).decode())


def test_a_reload_keeps_the_user_logged_in(server):
    create(OWNER).checkbox(key="bed-guide-0").check().run()
    with saved_login(OWNER):
        app = visit({"project": "workbench"})
        assert app.selectbox[0].value == "Workbench"
        assert visit().checkbox(key="bed-guide-0").value is True
    with saved_login(OWNER, ends=0):
        assert visit().selectbox


def test_log_out_also_forgets_the_saved_login(server):
    create(OWNER)
    with saved_login(OWNER):
        app = visit()
        button(app, "Log out").click().run()
        assert not app.selectbox
        app.run()
        assert not app.selectbox
        assert not visit().selectbox


def test_the_saved_login_cannot_claim_to_be_the_owner(server):
    create(OWNER)
    create("other@example.com")
    with saved_login("other@example.com", email=OWNER, id=f"id-{OWNER}"):
        assert not visit().selectbox


def test_a_broken_saved_login_or_no_connection_shows_the_login_page(server):
    create(OWNER)
    with patch("remember.stored", lambda: "nonsense"):
        assert button(visit(), "Log in")
    server.down = True
    with saved_login(OWNER):
        app = visit()
        assert button(app, "Log in") and "Could not reach" in app.error[0].value


def test_the_demo_works_without_a_user_and_saves_nothing(server):
    create(OWNER)
    before = json.dumps(server.rows)
    app = visit({"demo": "1"})
    assert app.selectbox[0].options == ["Floor bed", "Workbench"]
    app.checkbox(key="bed-guide-0").check().run()
    add_project(app, "Demo shelf")
    assert app.selectbox[0].value == "Demo shelf"
    assert json.dumps(server.rows) == before
    assert visit({"demo": "1"}).checkbox(key="bed-guide-0").value is False
    assert log_in(OWNER).checkbox(key="bed-guide-0").value is False


def test_the_demo_never_opens_the_ai(server):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    app.secrets.update({
        "SUPABASE_URL": "https://x.test/", "SUPABASE_KEY": "public-key", "OWNER_EMAIL": OWNER,
        "ANTHROPIC_API_KEY": "key", "AI_PASSWORD": "password",
    })
    app.query_params["demo"] = "1"
    app.run()
    assert not app.exception
    assert not [b for b in app.button if "HandyAId" in b.label]


def test_from_the_login_page_to_the_demo_and_back(server):
    app = visit()
    button(app, "Try the demo without a user").click().run()
    assert not app.exception and app.selectbox
    button(app, "Log in").click().run()
    assert not app.exception and not app.selectbox
    assert button(app, "Create user")


def test_the_demo_link_does_not_use_a_saved_login(server):
    create(OWNER).checkbox(key="bed-guide-0").check().run()
    with saved_login(OWNER):
        app = visit({"demo": "1"})
        assert app.checkbox(key="bed-guide-0").value is False
        button(app, "Log in").click().run()
        assert app.checkbox(key="bed-guide-0").value is True
