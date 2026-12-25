# DIY dashboard

A Streamlit app that keeps track of building projects at home. The user picks a project, ticks off items and steps, and sees what the remaining items cost.

**Live app:** https://my-diy-dashboard.streamlit.app

**Demo without a user:** https://my-diy-dashboard.streamlit.app/?demo=1

The app sleeps when nobody uses it. Click "Yes, get this app back up!" to wake it.

![The guide tab with a progress bar and a drawing of the first step](docs/screenshot.png)

## What it does

- HandyAId, the AI helper, makes new projects: write "I want to make a table" and get a shopping list, cut list, guide with pictures and safety checks
- Changes an AI project when you ask, for example "make it 20 cm longer"
- Shows a shopping list per project with quantity, price, store and link
- Calculates the cost of the items that are not bought yet
- Shows a step-by-step guide and a safety checklist with progress
- Lets people create a user and see only their own projects, when users are switched on
- Has a demo that anyone can try without a user (nothing is saved, and HandyAId is off)
- Lets you type in a project by hand
- Without users, keeps ticks and projects in the web address, so each visitor has a separate list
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

## Switch on users

Users are kept in [Supabase](https://supabase.com), which has a free plan. It stores the passwords safely; the app never saves them.

1. Create a project in Supabase.
2. Open **SQL Editor**, paste all of `supabase.sql` and run it once.
3. Under **Authentication**, in the settings for sign in with email, turn off **Confirm email**. Supabase's own email service is only meant for testing. To confirm emails, connect your own email service first.
4. Copy the project URL and the **publishable** key (starts with `sb_publishable_`). Never use the secret or service role key.
5. Add these lines to the app's secrets:

```toml
SUPABASE_URL = "https://your-project.supabase.co"
SUPABASE_KEY = "sb_publishable_..."
OWNER_EMAIL = "the email you log in with"
```

6. Open the app and create your own user first, with that email. The projects in `data.json` are shown only to the owner.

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
| `remember.py` | Keeps a user logged in after a reload |
| `look.py` | Colors and contrast |
| `accounts.py` | Logs users in and saves their projects in Supabase |
| `supabase.sql` | Makes the table, and the rules that keep users apart |
| `saved.py` | Packs projects into the web address when users are off |
| `data.json` | Projects, items, steps and safety checks. The app only reads it |
| `tests/test_users.py` | Checks login and that users cannot see each other's projects, with a stand-in for Supabase |
| `tests/test_app.py` | Checks the projects, totals, ticks and AI features. Never calls the real AI |

## Limits

- AI projects can contain mistakes. Prices and stores are estimates, and the links are web searches. Check measurements and safety before building.
- Users must log in again after a refresh, and cannot reset a forgotten password themselves.
- `data.json` is public for as long as this repository is public.
- Without users, the web address has room for a few AI projects. The app says so when it is full.
- Prices were typed in by hand and can be out of date. The items for the floor bed are not verified.
- An item without a fixed quantity is not part of the total.
- The guides are personal notes, not professional advice.

## License

MIT
