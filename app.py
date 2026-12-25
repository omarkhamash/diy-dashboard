import hmac
import json
import secrets
import time
from pathlib import Path
from urllib.parse import quote_plus

import streamlit as st

from accounts import AccountError, Accounts
from ai import AIError, Item, Project, make_project
from look import paint
from pictures import finished, guide_pictures
from remember import forget_login, remember, stored, unpack_login
from saved import MAX_ADDRESS, pack, unpack

st.set_page_config(page_title="My DIY dashboard", page_icon="🔨")
paint()


STORES = ["Bauhaus", "Silvan", "Harald Nyborg", "Jem & Fix", "IKEA", "Other"]

# --- Data: read from a file, never changed by a visitor ---
projects = json.loads((Path(__file__).parent / "data.json").read_text(encoding="utf-8"))


# --- Settings that must stay out of GitHub ---
def secret(name):
    try:
        return str(st.secrets.get(name, ""))
    except FileNotFoundError:
        return ""


# --- Users: with Supabase set up, everyone must log in and sees only their own projects ---
# Without it, ticks and projects live in the web address (?done=... and ?ai=...).
users_on = bool(secret("SUPABASE_URL") or secret("SUPABASE_KEY"))
accounts = Accounts(secret("SUPABASE_URL"), secret("SUPABASE_KEY"))


def read_address():
    """Returns (ticks, projects) from the web address."""
    found = [unpack(text) for text in st.query_params.get_all("ai")]
    return st.query_params.get_all("done"), dict(pair for pair in found if pair)


def open_dashboard(user):
    """Gets the user's saved ticks and projects. A new user keeps what was in the address."""
    saved = accounts.load(user)
    st.session_state.done, st.session_state.mine = saved or read_address()
    st.session_state.user = user
    if saved is None:
        save()
    for name in ("done", "ai"):
        st.query_params.pop(name, None)


def log_in_again():
    """After a reload: logs in with the proof saved in the browser. Tried once per visit."""
    if "tried" in st.session_state:
        return
    text = stored()
    if text is None:
        st.caption("Opening your dashboard…")
        st.stop()
    st.session_state.tried = True
    proof = unpack_login(text)
    if not proof:
        return
    try:
        open_dashboard(accounts.resume(proof))
        st.rerun()
    except AccountError as error:
        if error.refused:
            st.session_state.forget_login = True
        else:
            st.error(str(error))


def log_out():
    accounts.log_out(st.session_state.user)
    st.session_state.clear()
    st.session_state.tried = st.session_state.forget_login = True
    st.query_params.clear()


def start_demo():
    """Opens the projects in the file without a user. Nothing is saved, and HandyAId is off."""
    st.session_state.clear()
    st.session_state.demo = True
    st.session_state.done, st.session_state.mine = [], {}
    st.query_params["demo"] = "1"


def leave_demo():
    st.session_state.clear()
    st.query_params.clear()


def login_page():
    st.write("Log in to see your projects, or create a user to start your own.")
    log_in_tab, create_tab = st.tabs(["Log in", "Create user"])
    with log_in_tab, st.form("log_in"):
        email = st.text_input("Email", autocomplete="email")
        password = st.text_input("Password", type="password", autocomplete="current-password")
        if st.form_submit_button("Log in", type="primary"):
            enter(accounts.log_in, email, password)
    with create_tab, st.form("create_user"):
        email = st.text_input("Email", autocomplete="email")
        password = st.text_input(
            "Choose a password", type="password", autocomplete="new-password", help="At least 8 characters."
        )
        if st.form_submit_button("Create user", type="primary"):
            if len(password) < 8:
                st.error("The password must have at least 8 characters.")
            else:
                enter(accounts.sign_up, email, password)
    st.button("Try the demo without a user", on_click=start_demo)


def enter(how, email, password):
    """Logs in or creates a user, and opens the dashboard."""
    if not email.strip() or not password:
        st.error("Write your email and password.")
        return
    try:
        user = how(email.strip(), password)
        if user:
            open_dashboard(user)
    except AccountError as error:
        st.error(str(error))
        return
    if user:
        st.rerun()
    st.success("Almost done. Confirm your email with the link we sent you, and then log in.")


# --- State: which boxes are ticked, and the visitor's own projects ---
def done_keys():
    return st.session_state.done


def save():
    """Saves to the user's account, or to the web address when there are no users."""
    st.session_state.problem = ""
    if demo:
        return
    if users_on:
        try:
            accounts.save(st.session_state.user, st.session_state.done, st.session_state.mine)
        except AccountError as error:
            st.session_state.problem = f"Your last change is not saved. {error}"
        return
    texts, unsaved, room = [], [], MAX_ADDRESS
    for project_id, project in reversed(st.session_state.mine.items()):
        text = pack(project_id, project)
        if len(text) <= room:
            texts.insert(0, text)
            room -= len(text)
        else:
            unsaved.append(project.name)
    st.query_params["ai"] = texts
    st.query_params["done"] = st.session_state.done
    if unsaved:
        st.session_state.problem = (
            f"No room in the web address for: {', '.join(unsaved)}. "
            "Download it, or delete another project, before you close the page."
        )


def toggle(key):
    """Runs when a checkbox is clicked."""
    done = done_keys()
    if key in done:
        done.remove(key)
    else:
        done.append(key)
    save()


def tick(label, key):
    """Shows one checkbox that remembers its value."""
    return st.checkbox(plain(label), value=key in done_keys(), key=key, on_change=toggle, args=(key,))


def forget(project_id):
    """Removes one of the visitor's projects and its ticks."""
    mine.pop(project_id, None)
    st.session_state.done = [key for key in done_keys() if not key.startswith(f"{project_id}-")]


def keep(project, kind="ai", replaces=None):
    """Adds a new project, or puts a changed one in place of the old, and opens it.

    The id starts with the kind: ai for HandyAId, own for projects typed in by hand.
    """
    if replaces:
        forget(replaces)
    taken = [other["name"] for other in projects] + [other.name for other in mine.values()]
    name, number = project.name, 2
    while project.name in taken:
        project.name = f"{name} ({number})"
        number += 1
    mine[f"{kind}{secrets.token_hex(3)}"] = project
    save()
    st.session_state.open_next = project.name


def delete(project_id):
    """Runs when the delete button is clicked."""
    forget(project_id)
    save()


# --- Who is here? ---
if users_on and st.query_params.get("demo") and "user" not in st.session_state and "demo" not in st.session_state:
    start_demo()
demo = "demo" in st.session_state

if users_on and not demo and "user" not in st.session_state:
    log_in_again()

if users_on and not demo and "user" not in st.session_state:
    if st.session_state.get("forget_login"):
        forget_login()
    st.title("My DIY dashboard", anchor=False)
    login_page()
    st.stop()

if users_on and not demo:
    remember(st.session_state.user)
    # The projects in the file belong to the owner.
    owner = secret("OWNER_EMAIL").strip().lower()
    if st.session_state.user["email"].lower() != owner:
        projects = []
elif "mine" not in st.session_state:
    st.session_state.done, st.session_state.mine = read_address()
mine = st.session_state.mine


# --- Small helpers ---
def plain(text):
    """Shows text as it is written, so for example * and $ do not become formatting."""
    for sign in "\\`*_[]<>$~#":
        text = text.replace(sign, "\\" + sign)
    return text


def dkk(amount):
    """Formats 1234.5 as DKK 1,234.50."""
    return f"DKK {amount:,.2f}"


def row(key):
    """The name of a row in a list. look.py makes the finished ones paler."""
    return f"{'rowdone' if key in done_keys() else 'row'}-{key}"


def checklist(texts, prefix, pictures=None):
    """Shows a list of steps with a progress bar on top, and a picture under each step that has one."""
    if not texts:
        st.caption("Nothing here for this project.")
        return
    keys = [f"{prefix}-{number}" for number in range(len(texts))]
    finished = [key for key in keys if key in done_keys()]
    st.progress(len(finished) / len(texts), text=f"{len(finished)} of {len(texts)} done")
    for number, (text, key) in enumerate(zip(texts, keys), start=1):
        with st.container(border=True, key=row(key)):
            tick(f"{number}. {text}", key)
            if pictures and pictures[number - 1]:
                drawing, labels = pictures[number - 1]
                st.image(drawing, width="stretch")
                st.caption("  \n".join(plain(label) for label in labels))


def amount_text(item):
    if item["quantity"] is None:
        return "Quantity not fixed"
    return f"{item['quantity']} × {item['unit']}"


def shop_link(item):
    """The saved link, or a web search for items the AI came up with."""
    if item.get("url"):
        return item["url"]
    store = "" if item["store"] == "Other" else item["store"]
    return "https://www.google.com/search?q=" + quote_plus(f"{item['name']} {store}".strip())


def as_text(project, items):
    """The project as plain text, for the download button."""
    lines = [project["name"], project["description"], "", "SHOPPING LIST"]
    lines += [f"[ ] {i['name']} - {amount_text(i)} - {dkk(i['price'])} each - {i['store']}" for i in items]
    for title, key in [("TOOLS", "tools"), ("CUT LIST", "cut_list"), ("GUIDE", "guide"), ("SAFETY", "safety")]:
        if project.get(key):
            lines += ["", title] + [f"[ ] {text}" for text in project[key]]
    return "\n".join(lines)


# --- The AI needs an API key and a password, so strangers cannot spend the credits ---
def ai_ready():
    """True when the AI can be used. Otherwise shows what is missing."""
    if demo:
        st.caption("HandyAId is turned off in the demo, because each request costs money.")
        return False
    if not (secret("ANTHROPIC_API_KEY") and secret("AI_PASSWORD")):
        st.caption("HandyAId, the AI helper, is not switched on yet. The README explains how.")
        return False
    if st.session_state.get("unlocked"):
        return True
    with st.form("unlock", border=False):
        password = st.text_input("Password for HandyAId", type="password")
        if st.form_submit_button("Unlock HandyAId", type="primary"):
            if hmac.compare_digest(password.encode(), str(secret("AI_PASSWORD")).encode()):
                st.session_state.unlocked = True
                st.rerun()
            time.sleep(1)  # Makes guessing slow.
            st.error("Wrong password.")
    return False


def ask_ai(wish, project_id=None):
    """Makes a project, or changes the one with this id, and opens the result."""
    if not wish.strip():
        st.warning("Write what you want first.")
        return
    try:
        with st.spinner("HandyAId is planning and drawing your project. This can take a few minutes…"):
            project = make_project(secret("ANTHROPIC_API_KEY"), wish.strip(), mine.get(project_id))
    except AIError as error:
        st.error(plain(str(error)))
        return
    keep(project, replaces=project_id)
    st.rerun()


# --- Projects typed in by hand ---
def own_project_form():
    form = st.session_state.get("form_number", 0)  # A new number gives an empty form.
    with st.form("own", border=False):
        name = st.text_input("Name of the project", max_chars=80, key=f"own_name_{form}")
        description = st.text_input("Short description", max_chars=300, key=f"own_description_{form}")
        st.write("Shopping list")
        rows = st.data_editor(
            [{"Item": "", "Quantity": 1, "Price each (DKK)": 0.0, "Store": ""}],
            num_rows="dynamic",
            width="stretch",
            key=f"own_items_{form}",
            column_config={
                "Quantity": st.column_config.NumberColumn(min_value=1, step=1, default=1),
                "Price each (DKK)": st.column_config.NumberColumn(min_value=0, default=0.0),
                "Store": st.column_config.SelectboxColumn(options=STORES),
            },
        )
        steps = st.text_area("Steps, one on each line", max_chars=5000, key=f"own_steps_{form}")
        checks = st.text_area("Safety checks, one on each line", max_chars=2000, key=f"own_checks_{form}")
        if st.form_submit_button("Save project", type="primary"):
            add_own_project(name, description, rows, steps, checks)


def filled(value, otherwise):
    """An empty cell in the table is None, "" or NaN (the only value that is not equal to itself)."""
    return otherwise if value is None or value == "" or value != value else value


def add_own_project(name, description, rows, steps, checks):
    guide_lines = [line.strip() for line in steps.splitlines() if line.strip()]
    if not name.strip() or not guide_lines:
        st.warning("Write a name and at least one step.")
        return
    bought = [
        Item(
            name=str(row["Item"]).strip(), unit="pcs", quantity=int(filled(row["Quantity"], 1)),
            price=float(filled(row["Price each (DKK)"], 0)), store=filled(row["Store"], "Other"), note="",
        )
        for row in rows if str(filled(row["Item"], "")).strip()
    ]
    keep(
        Project(
            possible=True, message="", name=name.strip(), description=description.strip(), warning="",
            difficulty="Medium", hours=0, tools=[], items=bought, cut_list=[], guide=guide_lines, parts=[],
            pictures=[], safety=[line.strip() for line in checks.splitlines() if line.strip()],
        ),
        kind="own",
    )
    st.session_state.form_number = st.session_state.get("form_number", 0) + 1
    st.rerun()


# --- Page ---
with st.container(horizontal=True, vertical_alignment="center"):
    st.title("My DIY dashboard", anchor=False)
    if demo:
        st.button("Log in", on_click=leave_demo)
    elif users_on:
        st.button("Log out", on_click=log_out, help=f"Logged in as {plain(st.session_state.user['email'])}")

if demo:
    st.caption("This is a demo. Try everything you like: your changes are gone when you close or reload the page.")

if st.session_state.get("problem"):
    st.warning(plain(st.session_state.problem))

with st.container(border=True, key="handyaid"):
    st.subheader("HandyAId, your AI helper", anchor=False)
    st.caption("Say what you want to make. HandyAId writes the shopping list and a guide with pictures.")
    ready = ai_ready()
    if ready:
        with st.form("make", border=False):
            wish = st.text_area(
                "What do you want to make?",
                placeholder="I want to make a table for 4 people, in pine, for the balcony",
                max_chars=1000,
                height=90,
            )
            if st.form_submit_button("Ask HandyAId", type="primary"):
                ask_ai(wish)

with st.expander("Make a project yourself"):
    own_project_form()

# The visitor's projects get the same shape as the ones from the file.
everything = projects + [{"id": key, **project.model_dump()} for key, project in mine.items()]
if not everything:
    st.info("You have no projects yet. Make your first one above.")
    st.stop()
names = [project["name"] for project in everything]
if "open_next" in st.session_state:  # A project the AI just made.
    st.session_state.project = st.session_state.pop("open_next")
if st.session_state.get("project") not in names:
    # A new visit opens the project in the address (?project=...), if there is one.
    in_address = [project["name"] for project in everything if project["id"] == st.query_params.get("project")]
    st.session_state.project = (in_address or names)[0]
choice = st.selectbox("Project", names, key="project")
selected = everything[names.index(choice)]
st.query_params["project"] = selected["id"]
is_mine = selected["id"] in mine
made_by_ai = is_mine and selected["id"].startswith("ai")
items = selected["items"]

# An item without a quantity is not part of the total yet.
missing = items_left = 0
for number, item in enumerate(items):
    bought = f"{selected['id']}-item-{number}" in done_keys()
    if not bought:
        items_left += 1
        missing += (item["quantity"] or 0) * item["price"]

steps_done = sum(f"{selected['id']}-guide-{n}" in done_keys() for n in range(len(selected["guide"])))
safety_done = sum(f"{selected['id']}-safety-{n}" in done_keys() for n in range(len(selected["safety"])))

with st.container(horizontal=True, key="numbers"):
    with st.container(gap=None):
        st.metric("Left to buy", dkk(missing), help="The price leaves out items without a fixed quantity.")
        if items:
            st.caption(f"{items_left} {'item' if items_left == 1 else 'items'} left" if items_left else "All bought")
    st.metric("Guide steps", f"{steps_done} of {len(selected['guide'])}")
    st.metric("Safety checks", f"{safety_done} of {len(selected['safety'])}")

overview, shopping, guide, safety = st.tabs(["Overview", "Shopping", "Guide", "Safety"])

with overview:
    st.write(plain(selected["description"]))
    if selected["warning"]:
        st.warning(plain(selected["warning"]))
    if made_by_ai:
        st.caption(f"{selected['difficulty']} · about {selected['hours']:g} hours")
    if drawing := finished(selected):
        st.image(drawing, width="stretch")

    if steps_done < len(selected["guide"]):
        next_step = next(
            text for n, text in enumerate(selected["guide"]) if f"{selected['id']}-guide-{n}" not in done_keys()
        )
        with st.container(border=True):
            st.caption("Next step")
            st.write(plain(next_step))
    else:
        st.success("All steps are done. Nice work!")

    for title, key in [("Tools", "tools"), ("Cut list", "cut_list")]:
        if selected.get(key):
            st.subheader(title, anchor=False)
            st.markdown("\n".join(f"- {plain(text)}" for text in selected[key]))

    if made_by_ai:
        st.caption("Check the measurements and safety yourself before you cut or build.")
        if ready:
            with st.form("change", clear_on_submit=True):
                change = st.text_input(
                    "Ask HandyAId to change this project", placeholder="Make it 20 cm longer and use oak", max_chars=500
                )
                st.caption("A changed project starts with no ticks.")
                if st.form_submit_button("Ask for the change"):
                    ask_ai(change, selected["id"])

    with st.container(horizontal=True):
        st.download_button(
            "Download as text", as_text(selected, items), file_name="diy-project.txt", icon=":material/download:"
        )
        if is_mine:
            st.button("Delete project", icon=":material/delete:", on_click=delete, args=(selected["id"],))

with shopping:
    if not items:
        st.caption("Nothing to buy for this project.")
    if made_by_ai:
        st.caption("Prices and stores are estimates. The links search the web for the item.")
    stores = list(dict.fromkeys(item["store"] for item in items))
    for store in stores:
        st.subheader("Other stores" if store == "Other" else store, anchor=False)
        for number, item in enumerate(items):
            if item["store"] != store:
                continue
            with st.container(border=True, key=row(f"{selected['id']}-item-{number}")):
                tick(item["name"], f"{selected['id']}-item-{number}")
                link = "Search" if is_mine else "Open in store"
                st.caption(
                    f"{plain(amount_text(item))} · {dkk(item['price'])} per {plain(item['unit'])}"
                    f" · [{link}]({shop_link(item)})"
                )
                if item.get("note"):
                    st.caption(f"Note: {plain(item['note'])}")

with guide:
    pictures = guide_pictures(selected)
    if any(pictures):
        note = "The green parts are the ones you work on in that step."
        if selected.get("example_sizes"):
            note += " The drawings show the idea, not exact measurements, so measure your own project."
        st.caption(note)
    elif made_by_ai:
        st.caption("This project was made before HandyAId could draw. Ask for a change to get pictures.")
    checklist(selected["guide"], f"{selected['id']}-guide", pictures)

with safety:
    checklist(selected["safety"], f"{selected['id']}-safety")

st.divider()
if demo:
    st.caption("Nothing is saved in the demo. Create a user to keep your own projects.")
elif users_on:
    st.caption("Your ticks and projects are saved to your user. Only you can see them here.")
else:
    st.caption("Your ticks and projects are saved in the web address. Bookmark the page to keep them.")
