import hmac
import json
import secrets
import time
from pathlib import Path
from urllib.parse import quote_plus

import streamlit as st

from ai import AIError, make_project
from pictures import finished, guide_pictures
from saved import MAX_ADDRESS, pack, unpack

st.set_page_config(page_title="My DIY dashboard", page_icon="🔨")


# --- Data: read from a file, never changed by a visitor ---
projects = json.loads((Path(__file__).parent / "data.json").read_text(encoding="utf-8"))


# --- State: each visitor's ticks live in the web address (?done=...) ---
def done_keys():
    return st.query_params.get_all("done")


def toggle(key):
    """Runs when a checkbox is clicked. Adds or removes its key in the address."""
    done = done_keys()
    if key in done:
        done.remove(key)
    else:
        done.append(key)
    st.query_params["done"] = done


def tick(label, key):
    """Shows one checkbox that remembers its value in the address."""
    return st.checkbox(plain(label), value=key in done_keys(), key=key, on_change=toggle, args=(key,))


# --- State: AI projects also live in the address (?ai=...) ---
if "mine" not in st.session_state:
    found = [unpack(text) for text in st.query_params.get_all("ai")]
    st.session_state.mine = dict(pair for pair in found if pair)
mine = st.session_state.mine


def save_mine():
    """Writes the AI projects to the address, newest first, as long as there is room."""
    texts, unsaved, room = [], [], MAX_ADDRESS
    for project_id, project in reversed(mine.items()):
        text = pack(project_id, project)
        if len(text) <= room:
            texts.insert(0, text)
            room -= len(text)
        else:
            unsaved.append(project.name)
    st.query_params["ai"] = texts
    st.session_state.unsaved = unsaved


def forget(project_id):
    """Removes an AI project and its ticks."""
    mine.pop(project_id, None)
    st.query_params["done"] = [key for key in done_keys() if not key.startswith(f"{project_id}-")]


def keep(project, replaces=None):
    """Adds a new AI project, or puts a changed one in place of the old, and opens it."""
    if replaces:
        forget(replaces)
    taken = [other["name"] for other in projects] + [other.name for other in mine.values()]
    name, number = project.name, 2
    while project.name in taken:
        project.name = f"{name} ({number})"
        number += 1
    mine[f"ai{secrets.token_hex(3)}"] = project
    save_mine()
    st.session_state.open_next = project.name


def delete(project_id):
    """Runs when the delete button is clicked."""
    forget(project_id)
    save_mine()


# --- Small helpers ---
def plain(text):
    """Shows text as it is written, so for example * and $ do not become formatting."""
    for sign in "\\`*_[]<>$~#":
        text = text.replace(sign, "\\" + sign)
    return text


def dkk(amount):
    """Formats 1234.5 as DKK 1,234.50."""
    return f"DKK {amount:,.2f}"


def checklist(texts, prefix, pictures=None):
    """Shows a list of steps with a progress bar on top, and a picture under each step that has one."""
    keys = [f"{prefix}-{number}" for number in range(len(texts))]
    finished = [key for key in keys if key in done_keys()]
    st.progress(len(finished) / len(texts), text=f"{len(finished)} of {len(texts)} done")
    for number, (text, key) in enumerate(zip(texts, keys), start=1):
        with st.container(border=True):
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
def secret(name):
    try:
        return st.secrets.get(name, "")
    except FileNotFoundError:
        return ""


def ai_ready():
    """True when the AI can be used. Otherwise shows what is missing."""
    if not (secret("ANTHROPIC_API_KEY") and secret("AI_PASSWORD")):
        st.caption("HandyAId, the AI helper, is not switched on yet. The README explains how.")
        return False
    if st.session_state.get("unlocked"):
        return True
    with st.form("unlock", border=False):
        password = st.text_input("Password for HandyAId", type="password")
        if st.form_submit_button("Unlock HandyAId"):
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


# --- Page ---
st.title("My DIY dashboard")

with st.container(border=True):
    st.subheader("🤖 HandyAId")
    st.write("Your AI helper for DIY. Tell HandyAId what you want to make, and it writes the shopping list and a guide with pictures.")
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

if st.session_state.get("unsaved"):
    st.warning(
        "No room in the web address for: "
        + plain(", ".join(st.session_state.unsaved))
        + ". Download it, or delete another HandyAId project, before you close the page."
    )

# AI projects get the same shape as the ones from the file.
everything = projects + [{"id": key, **project.model_dump()} for key, project in mine.items()]
names = [project["name"] for project in everything]
if "open_next" in st.session_state:  # A project the AI just made.
    st.session_state.project = st.session_state.pop("open_next")
if st.session_state.get("project") not in names:
    # A new visit opens the project in the address (?project=...), if there is one.
    in_address = [project["name"] for project in everything if project["id"] == st.query_params.get("project")]
    st.session_state.project = (in_address or names)[0]
choice = st.selectbox("Choose project", names, key="project")
selected = everything[names.index(choice)]
st.query_params["project"] = selected["id"]
made_by_ai = selected["id"] in mine
items = selected["items"]

# An item without a quantity is not part of the total yet.
missing = 0
for number, item in enumerate(items):
    bought = f"{selected['id']}-item-{number}" in done_keys()
    if not bought and item["quantity"] is not None:
        missing += item["quantity"] * item["price"]

steps_done = sum(f"{selected['id']}-guide-{n}" in done_keys() for n in range(len(selected["guide"])))
safety_done = sum(f"{selected['id']}-safety-{n}" in done_keys() for n in range(len(selected["safety"])))

with st.container(horizontal=True):
    st.metric("Left to buy", dkk(missing), border=True, help="Items without a fixed quantity are not included.")
    st.metric("Guide steps", f"{steps_done} of {len(selected['guide'])}", border=True)
    st.metric("Safety checks", f"{safety_done} of {len(selected['safety'])}", border=True)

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
        st.info(f"**Next step:** {plain(next_step)}")
    else:
        st.success("All steps are done. Nice work!")

    for title, key in [("Tools", "tools"), ("Cut list", "cut_list")]:
        if selected.get(key):
            st.subheader(title)
            st.markdown("\n".join(f"- {plain(text)}" for text in selected[key]))

    if made_by_ai:
        st.caption("Check the measurements and safety yourself before you cut or build.")
        if ready:
            with st.form("change", clear_on_submit=True):
                change = st.text_input(
                    "🤖 Ask HandyAId to change this project", placeholder="Make it 20 cm longer and use oak", max_chars=500
                )
                st.caption("A changed project starts with no ticks.")
                if st.form_submit_button("Ask for the change"):
                    ask_ai(change, selected["id"])

    with st.container(horizontal=True):
        st.download_button(
            "Download as text", as_text(selected, items), file_name="diy-project.txt", icon=":material/download:"
        )
        if made_by_ai:
            st.button("Delete project", icon=":material/delete:", on_click=delete, args=(selected["id"],))

with shopping:
    if made_by_ai:
        st.caption("Prices and stores are estimates. The links search the web for the item.")
    stores = list(dict.fromkeys(item["store"] for item in items))
    for store in stores:
        st.subheader("Other stores" if store == "Other" else store)
        for number, item in enumerate(items):
            if item["store"] != store:
                continue
            with st.container(border=True):
                tick(item["name"], f"{selected['id']}-item-{number}")
                link = "Search" if made_by_ai else "Open in store"
                st.caption(
                    f"{plain(amount_text(item))} · {dkk(item['price'])} per {plain(item['unit'])}"
                    f" · [{link}]({shop_link(item)})"
                )
                if item.get("note"):
                    st.caption(f"Note: {plain(item['note'])}")

with guide:
    pictures = guide_pictures(selected)
    if any(pictures):
        st.caption("The green parts are the ones you work on in that step. Drawings are simplified.")
        if selected.get("example_sizes"):
            st.caption("These drawings show the idea, not exact measurements. Measure your own project.")
    elif made_by_ai:
        st.caption("This project was made before HandyAId could draw. Ask for a change to get pictures.")
    checklist(selected["guide"], f"{selected['id']}-guide", pictures)

with safety:
    checklist(selected["safety"], f"{selected['id']}-safety")

st.divider()
st.caption("Your ticks and HandyAId projects are saved in the web address. Bookmark the page to keep them.")
