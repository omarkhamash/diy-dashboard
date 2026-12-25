# DIY dashboard

A Streamlit app that keeps track of building projects at home. The user picks a project, ticks off items and steps, and sees what the remaining items cost.

**Live app:** https://diy-dashboard-wbennhqwxveqmpphptvef5.streamlit.app

The app is in Danish. It sleeps when nobody uses it. Click "Yes, get this app back up!" to wake it.

![The guide tab with a progress bar and two finished steps](docs/screenshot.png)

## What it does

- Shows a shopping list per project with quantity, price, store and link
- Calculates the cost of the items that are not bought yet
- Shows a step-by-step guide and a safety checklist with progress
- Keeps the ticks in the web address, so each visitor has a separate list

## Run it locally

```
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Run the tests

```
pip install pytest
python -m pytest
```

## How it is built

| File | Purpose |
| --- | --- |
| `app.py` | The page and its logic |
| `data.json` | Projects, items, steps and safety checks. The app only reads it |
| `tests/test_app.py` | Opens every project, checks the total and checks that ticks stay private |

## Limits

- Prices were typed in by hand and can be out of date. The items for the floor bed are not verified.
- An item without a fixed quantity is not part of the total.
- The guides are personal notes, not professional advice.

## License

MIT
