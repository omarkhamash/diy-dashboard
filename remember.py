"""Remembers a login in the browser's own storage, so the user is still logged in after a reload.

It holds the proof from Supabase, never the password. Who the user is, is never read from
the browser: Supabase is asked every time. (Streamlit Cloud does not pass on cookies.)
"""
import base64
import json

import streamlit as st

NAME = "diy_login"

reader = st.components.v2.component(
    "read_login",
    js=f"""export default function({{ setStateValue }}) {{
        let proof = "";
        try {{ proof = localStorage.getItem("{NAME}") || ""; }} catch {{}}
        setStateValue("proof", proof);
    }}""",
)


def stored():
    """The text saved in the browser. None until the browser has answered."""
    return reader(key="read_login", height=1, on_proof_change=lambda: None).proof


def unpack_login(text):
    """The proof from the saved text, or None."""
    try:
        data = json.loads(base64.urlsafe_b64decode(text))
        return {"token": str(data["token"]), "refresh": str(data["refresh"]), "ends": float(data["ends"])}
    except (ValueError, KeyError, TypeError):
        return None


def run(script):
    st.html(f"<script>try {{ {script} }} catch {{}}</script>", unsafe_allow_javascript=True)


def remember(session):
    data = json.dumps({name: session[name] for name in ("token", "refresh", "ends")})
    run(f"localStorage.setItem('{NAME}', '{base64.urlsafe_b64encode(data.encode()).decode()}')")


def forget_login():
    run(f"localStorage.removeItem('{NAME}')")
