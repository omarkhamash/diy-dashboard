"""The look of the page: white and gray with one green, and thin lines instead of boxes."""
import streamlit as st

# name: (light mode, dark mode). The browser picks one, so text and background always match.
COLORS = {
    "line": ("#e1e4e8", "#2e3136"),
    "field": ("#b4bac2", "#555a62"),
    "soft": ("#565d67", "#a9afb8"),
    "ink": ("#16181d", "#ececee"),
    "track": ("#eef0f2", "#202327"),
    "chosen": ("#ffffff", "#3a3e45"),
}

STYLE = """
[data-testid="stMainBlockContainer"] { padding-top: 4rem; }
h1 { font-size: 1.9rem !important; font-weight: 700 !important; letter-spacing: -0.02em; padding: 0 !important; }
h2 { font-size: 1.5rem !important; font-weight: 700 !important; letter-spacing: -0.01em; padding: 0 !important; }
h3 { font-size: 1.1rem !important; font-weight: 600 !important; padding: 0 !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--soft); opacity: 1; }
[data-testid="stWidgetLabel"] p { font-weight: 600; }

/* Tabs: one gray bar, where the chosen tab stands out */
[role="tablist"] { display: flex; gap: 4px; padding: 4px; background: var(--track); border-radius: 10px; border: 0; box-shadow: none; }
[role="tab"] {
  flex: 1 1 0; min-width: 0; justify-content: center; height: 40px; margin: 0; padding: 0 4px;
  border-radius: 7px; color: var(--soft);
}
[role="tab"] p { font-size: 1rem; font-weight: 600; }
[role="tab"]:hover { color: var(--ink); }
[role="tab"][aria-selected="true"] { background: var(--chosen); color: var(--ink); box-shadow: 0 1px 3px rgb(0 0 0 / .16); }
[role="tab"] .react-aria-SelectionIndicator { display: none; }
[data-testid="stTabs"] > div::after, [data-testid="stTabs"] > div::before { display: none; }

/* Rows in a list: a thin line between them */
[class*="st-key-row"] { border: 0; border-bottom: 1px solid var(--line); border-radius: 0; padding: 4px 0 18px; }
[class*="st-key-row"] [data-testid="stCheckbox"] p { font-weight: 600; }
[class*="st-key-rowdone"] [data-testid="stCheckbox"] p { font-weight: 400; color: var(--soft); }
[data-testid="stCheckbox"] label > span + div { box-shadow: 0 0 0 1px var(--field); }

[role="tabpanel"] h3 { margin-top: 14px; }

/* The three numbers, in one line */
[data-testid="stMetricValue"] { font-size: 1.4rem; font-weight: 650; }
.st-key-numbers { border-block: 1px solid var(--line); padding-block: 14px; flex-wrap: nowrap; }
.st-key-numbers > * { flex: 1 1 0; min-width: 0; }
@media (max-width: 640px) { .st-key-numbers > * { flex: 1 1 auto; width: auto; } .st-key-numbers [data-testid="stMetricValue"] { font-size: 1.15rem; } }
[data-testid="stMetricLabel"] p { color: var(--soft); font-size: .9rem; }

[data-testid="stSelectbox"] [data-baseweb="select"] > div, [data-testid="stSelectbox"] [role="group"],
[data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"] { border: 1px solid var(--field); }
"""


def paint():
    names = "".join(f"--{name}: light-dark({light}, {dark});" for name, (light, dark) in COLORS.items())
    st.html(f"<style>.stApp {{{names}}}{STYLE}</style>")
