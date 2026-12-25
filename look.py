"""Colors and contrast. Each part of the page has its own color, so it is easy to find."""
import streamlit as st

# name: (light mode, dark mode). The browser picks one, so text and background always match.
COLORS = {
    "card": ("#ffffff", "#1e2622"),
    "line": ("#c3cbc4", "#4a5650"),
    "soft": ("#46514b", "#c2cbc5"),
    "tab-text": ("#1b2420", "#eef0ec"),
    "active": ("#1f6b4a", "#2a7d59"),
    "money": ("#fde9c4", "#4d3a14"),
    "steps": ("#cfead9", "#1f4a36"),
    "safety": ("#d3e4f8", "#1f3b5c"),
    "done": ("#e1f2e7", "#1b3a2b"),
    "ai": ("#174c38", "#1a5039"),
}

STYLE = """
/* Text that was too pale */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--soft); opacity: 1; }

/* Tabs that look like buttons */
[role="tablist"] { gap: 8px; flex-wrap: wrap; border: 0; box-shadow: none; padding-bottom: 4px; }
[role="tab"] {
  background: var(--card); color: var(--tab-text); border: 1.5px solid var(--line); border-radius: 10px;
  padding: 10px 18px; height: auto; min-height: 46px; margin: 0;
}
[role="tab"] p { font-size: 1.05rem; font-weight: 600; }
[role="tab"]:hover { border-color: var(--active); color: var(--tab-text); }
[role="tab"][aria-selected="true"] { background: var(--active); border-color: var(--active); color: #fff; }
[role="tab"][aria-selected="true"] * { color: #fff; }
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"], [role="tab"] .react-aria-SelectionIndicator { display: none; }

/* Cards */
[class*="st-key-card"], [data-testid="stExpander"] details, [data-testid="stForm"] {
  background: var(--card); border-color: var(--line);
}
[class*="st-key-carddone"] { background: var(--done); border-color: var(--active); }

/* Boxes to tick and the project list */
[data-testid="stCheckbox"] label > span + div { box-shadow: 0 0 0 1.5px var(--soft); }
[data-testid="stSelectbox"] [data-baseweb="select"] > div, [data-testid="stSelectbox"] [role="group"] {
  background: var(--card); border: 1.5px solid var(--soft);
}
[data-testid="stWidgetLabel"] p { font-weight: 600; }
[data-testid="stCheckbox"] [data-testid="stWidgetLabel"] p { font-weight: 400; }

/* HandyAId */
.st-key-handyaid { background: var(--ai); border-color: var(--ai); }
.st-key-handyaid h3, .st-key-handyaid p, .st-key-handyaid [data-testid="stCaptionContainer"] p { color: #fff; }
.st-key-handyaid [data-testid="stForm"] { background: transparent; }
.st-key-handyaid button p { color: inherit; }
.st-key-handyaid [data-testid="stFormSubmitButton"] button { background: #ffd27a; border-color: #ffd27a; color: #1b2420; }

/* The three numbers */
.st-key-money [data-testid="stMetric"] { background: var(--money); border-color: transparent; }
.st-key-steps [data-testid="stMetric"] { background: var(--steps); border-color: transparent; }
.st-key-safety [data-testid="stMetric"] { background: var(--safety); border-color: transparent; }
[data-testid="stMetricLabel"] p { font-weight: 600; font-size: 1rem; }
[data-testid="stMetricValue"] { font-weight: 700; }
"""


def paint():
    names = "".join(f"--{name}: light-dark({light}, {dark});" for name, (light, dark) in COLORS.items())
    st.html(f"<style>.stApp {{{names}}}{STYLE}</style>")
