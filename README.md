# DIY dashboard

A Streamlit app that keeps track of building projects at home. The user picks a project, ticks off items and steps, and sees what the remaining items cost.

**Live app:** https://diy-dashboard-wbennhqwxveqmpphptvef5.streamlit.app

The app sleeps when nobody uses it. Click "Yes, get this app back up!" to wake it.

![The guide tab with a progress bar and two finished steps](docs/screenshot.png)

## What it does

- HandyAId, the AI helper, makes new projects: write "I want to make a table" and get a shopping list, cut list, guide with pictures and safety checks
- Changes an AI project when you ask, for example "make it 20 cm longer"
- Shows a shopping list per project with quantity, price, store and link
- Calculates the cost of the items that are not bought yet
- Shows a step-by-step guide and a safety checklist with progress
- Keeps the ticks and AI projects in the web address, so each visitor has a separate list
- Downloads a project as text

## Run it locally

```
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Switch on the AI

The AI needs a Claude API key from https://platform.claude.com and a password you choose. The password stops strangers from spending your credits, because the app is public.

- **On Streamlit Cloud:** open the app's Settings, then Secrets, and add the two lines below.
- **On your own computer:** put them in `.streamlit/secrets.toml`. Git ignores that file. Never commit it.

```toml
ANTHROPIC_API_KEY = "your key"
AI_PASSWORD = "a long password you choose"
```

Without them, the rest of the app works as normal.

## Run the tests

```
pip install pytest
python -m pytest
```

## How it is built

| File | Purpose |
| --- | --- |
| `app.py` | The page and its logic |
| `ai.py` | Asks Claude for a project and checks the answer |
| `pictures.py` | Draws a picture for each guide step from the sizes of the parts |
| `saved.py` | Packs AI projects into the web address |
| `data.json` | Projects, items, steps and safety checks. The app only reads it |
| `tests/test_app.py` | Checks the projects, totals, ticks and AI features. Never calls the real AI |

## Limits

- AI projects can contain mistakes. Prices and stores are estimates, and the links are web searches. Check measurements and safety before building.
- The web address has room for a few AI projects. The app says so when it is full.
- Prices were typed in by hand and can be out of date. The items for the floor bed are not verified.
- An item without a fixed quantity is not part of the total.
- The guides are personal notes, not professional advice.

## License

MIT
