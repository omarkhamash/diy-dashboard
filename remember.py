"""Remembers a login in a cookie, so the user is still logged in after a reload.

The cookie holds the proof from Supabase, never the password. Who the user is, is never
read from the cookie: Supabase is asked every time.
"""
import base64
import json

import streamlit as st

NAME = "diy_login"
DAYS = 30


def cookie():
    return st.context.cookies.get(NAME, "")


def remembered():
    """The proof saved in the browser, or None."""
    try:
        data = json.loads(base64.urlsafe_b64decode(cookie()))
        return {"token": str(data["token"]), "refresh": str(data["refresh"]), "ends": float(data["ends"])}
    except (ValueError, KeyError, TypeError):
        return None


def write(value, seconds):
    st.html(
        f"<script>document.cookie = '{NAME}={value}; Path=/; Max-Age={seconds}; SameSite=Lax'"
        " + (location.protocol === 'https:' ? '; Secure' : '');</script>",
        unsafe_allow_javascript=True,
    )


def remember(session):
    data = json.dumps({name: session[name] for name in ("token", "refresh", "ends")})
    write(base64.urlsafe_b64encode(data.encode()).decode(), DAYS * 24 * 60 * 60)


def forget_login():
    write("", 0)
