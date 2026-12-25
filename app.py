import json

import streamlit as st

st.set_page_config(page_title="Mit DIY-dashboard", page_icon="🔨")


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
    st.progress(len(finished) / len(texts), text=f"{len(finished)} af {len(texts)} klaret")
    for text, key in zip(texts, keys):
        tick(text, key)


def kroner(amount):
    """Formats 1234.5 the Danish way: 1.234,50 kr."""
    text = f"{amount:,.2f}"
    return text.replace(",", " ").replace(".", ",").replace(" ", ".") + " kr."


# --- Page ---
st.title("Mit DIY-dashboard")
st.write("Vælg et projekt, og kryds varer og trin af undervejs.")

names = [project["name"] for project in projects]
choice = st.selectbox("Vælg projekt", names)
selected = projects[names.index(choice)]
items = selected["items"]

# An item without a quantity is not part of the total yet.
missing = 0
for number, item in enumerate(items):
    bought = f"{selected['id']}-item-{number}" in done_keys()
    if not bought and item["quantity"] is not None:
        missing += item["quantity"] * item["price"]

overview, shopping, guide, safety = st.tabs(["Overblik", "Indkøb", "Guide", "Sikkerhed"])

with overview:
    st.write(selected["description"])
    if selected["warning"]:
        st.warning(selected["warning"])
    left, middle, right = st.columns(3)
    left.metric("Mangler at købe", kroner(missing))
    middle.metric("Trin i guiden", len(selected["guide"]))
    right.metric("Sikkerhedstjek", len(selected["safety"]))

with shopping:
    st.metric("Mangler at købe", kroner(missing), help="Varer uden fastlagt mængde er ikke med.")
    for number, item in enumerate(items):
        tick(item["name"], f"{selected['id']}-item-{number}")
        amount = "Mængde ikke fastlagt" if item["quantity"] is None else f"{item['quantity']} × {item['unit']}"
        st.caption(f"{amount} · {kroner(item['price'])} pr. {item['unit']} · [{item['store']}]({item['url']})")
        if item.get("note"):
            st.caption(f"Bemærk: {item['note']}")

with guide:
    checklist(selected["guide"], f"{selected['id']}-guide")

with safety:
    checklist(selected["safety"], f"{selected['id']}-safety")

st.divider()
st.caption("Dine krydser gemmes i webadressen. Bogmærk siden for at beholde dem.")
