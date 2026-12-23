# Raised bed garden: instructions for Claude Code

A planner for raised bed gardens, for first-time gardeners. On the user's computer it saves to
data/garden.db with no sign-in; online (Streamlit Community Cloud) people sign in with Google and
gardens are saved in a Neon Postgres database. Read README.md first.

## Setup and running
- Use `uv` for Python and dependencies. Never use pip, venv, conda or another environment tool.
- Run: `uv run streamlit run app.py --server.port 8575 --server.headless true --server.address localhost`
  (preview config: `.claude/launch.json`, name "garden-app"). Keep `--server.address` out of
  `.streamlit/config.toml`, because Streamlit Cloud reads that file too.
- Test in the preview with a throwaway database (`GARDEN_DB=/some/temp/file.db`), never with the
  user's data/garden.db.
- Keep `pyproject.toml` and `requirements.txt` in sync. Don't delete `requirements.txt`.
- Tests: `uv run pytest`. After any change to data/plants or data/neighbors.json, run
  `uv run python tools/check_data.py --all` too.
- Nothing goes to GitHub or Streamlit Cloud until the user says so. Pushing is two steps, each with
  the user's OK: `dev` first, then `main`. Commits use the GitHub no-reply email (set in this repo).
- Online version (decided by the user 2026-12-22): Google sign-in (st.login) for anyone with a Google
  account, gardens in Neon Postgres. Every store query must filter by `owner` (garden/account.py);
  the database must never hold emails, names or raw Google IDs. Keep "Delete my garden" working.
  The computer version stays separate and needs no sign-in. SQL in garden/store.py must run on both
  SQLite and Postgres: give each parameter its own name within a statement (Postgres can read one
  name used twice as two types; a test checks this), and run the Neon test after any SQL change.
- Google sign-in needs `streamlit[auth]` (Authlib and httpx), not Authlib alone.
- Secrets live only in .streamlit/secrets.toml (git-ignored) and the Streamlit Cloud Secrets box. The
  user fills them in; never type, print or commit them. Test the online pages with the
  "garden-app-online" preview (port 8577, local SQLite stand-in), and the real database only with
  `GARDEN_TEST_NEON=1 uv run pytest -k online_database`.

## Plant advice
- Plant files follow docs/PLANT_SCHEMA.md. Facts come from university extension services, at least
  two sources from different publishers per plant, written in plain words, never copied sentences.
  Cite only pages actually opened.
- Pest and disease fixes are hands-on first. Organic options come only from data/organic.json:
  the six products the user approved on 2026-12-22 (insecticidal soap, neem or horticultural oil, Bt,
  kaolin clay, iron phosphate slug bait, potassium bicarbonate). Plant files point to them with
  `problems[].organic` (set by `tools/link_organic.py`) and never name products. Pyrethrin, spinosad,
  copper, sulfur, diatomaceous earth, homemade and synthetic sprays stay out, and swallowtail
  caterpillars never get sprays. The checker enforces this.
- Neighbor pairs carry an honest evidence label (research, practical, mixed, tradition).
- Numbers that were estimates or disputed are listed in docs/DATA_REVIEW.md. Update it when you
  change one.

## Location data
- Zones: PRISM ZIP code lists, kept unchanged (their terms forbid altering the data; credit PRISM
  with URL and access date). Frost dates: NOAA normals (public domain). ZIP points: Census
  Gazetteer (public domain). Downloading new copies needs the user's OK.
- The ZIP code is never sent to a geocoding service. On the computer it stays local; online it is
  saved with the signed-in person's garden.
- Weather (garden/weather.py): Open-Meteo only, approved by the user 2026-12-22. Send nothing but the
  ZIP center rounded to 2 decimals; cache 3 hours; credit Open-Meteo (CC BY 4.0) where weather shows.
  Tests never call it: build Weather objects by hand.

## Style
- Plain language for beginners. No emojis anywhere (UI, docs, captions). Monochrome Material icons
  are fine.
- The look matches the MACSC Recipe Finder (decided by the user 2026-12-22): black on cream
  (#F2EAD3), Rubik text, Londrina Solid headings, pill buttons, a text size strip (A, A+, A++;
  A is the default) and a light / dark switch, saved with the garden. Styling lives in
  garden/look.py; the light colors and fonts are in .streamlit/config.toml, and a test checks the two
  agree. Fonts are kept in static/fonts with their licenses: never load fonts from Google Fonts or
  another outside server.
- Labels must never be cut off, at any text size. For a row of text with buttons beside it, use
  `ui.text_and_buttons`, not a narrow `st.columns` column. Check new pages at A++ and in dark mode.
