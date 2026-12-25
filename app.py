import json

import streamlit as st

st.set_page_config(page_title="My DIY dashboard", page_icon="🔨")


# --- Data: read from a file, never changed by a visitor ---
with open("data.json", "r", encoding="utf-8") as f:
    projects = json.load(f)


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
    return st.checkbox(label, value=key in done_keys(), key=key, on_change=toggle, args=(key,))


def checklist(texts, prefix):
    """Shows a list of steps with a progress bar on top."""
    keys = [f"{prefix}-{number}" for number in range(len(texts))]
    finished = [key for key in keys if key in done_keys()]
    st.progress(len(finished) / len(texts), text=f"{len(finished)} of {len(texts)} done")
    for text, key in zip(texts, keys):
        tick(text, key)


def dkk(amount):
    """Formats 1234.5 as DKK 1,234.50."""
    return f"DKK {amount:,.2f}"


# --- Page ---
st.title("My DIY dashboard")
st.write("Choose a project and tick off items and steps along the way.")

names = [project["name"] for project in projects]
choice = st.selectbox("Choose project", names)
selected = projects[names.index(choice)]
items = selected["items"]

# An item without a quantity is not part of the total yet.
missing = 0
for number, item in enumerate(items):
    bought = f"{selected['id']}-item-{number}" in done_keys()
    if not bought and item["quantity"] is not None:
        missing += item["quantity"] * item["price"]

overview, shopping, guide, safety = st.tabs(["Overview", "Shopping", "Guide", "Safety"])

with overview:
    st.write(selected["description"])
    if selected["warning"]:
        st.warning(selected["warning"])
    left, middle, right = st.columns(3)
    left.metric("Left to buy", dkk(missing))
    middle.metric("Guide steps", len(selected["guide"]))
    right.metric("Safety checks", len(selected["safety"]))

with shopping:
    st.metric("Left to buy", dkk(missing), help="Items without a fixed quantity are not included.")
    for number, item in enumerate(items):
        tick(item["name"], f"{selected['id']}-item-{number}")
        amount = "Quantity not fixed" if item["quantity"] is None else f"{item['quantity']} × {item['unit']}"
        st.caption(f"{amount} · {dkk(item['price'])} per {item['unit']} · [{item['store']}]({item['url']})")
        if item.get("note"):
            st.caption(f"Note: {item['note']}")

with guide:
    checklist(selected["guide"], f"{selected['id']}-guide")

with safety:
    checklist(selected["safety"], f"{selected['id']}-safety")

st.divider()
st.caption("Your ticks are saved in the web address. Bookmark the page to keep them.")
