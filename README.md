# Raised bed garden

A planner for raised bed gardens, written for first-time gardeners. It walks you through five
steps:

1. **Where you garden.** Your ZIP code gives your hardiness zone and your frost dates, and the app
   explains the difference: the zone decides which perennials live through winter, and the frost
   dates decide when to plant vegetables.
2. **Your beds.** Each bed's size, soil depth, sun and which side faces north.
3. **What to grow.** 28 plants (17 vegetables, 7 herbs, strawberries and 3 helper flowers), each
   checked against your season, beds and zone.
4. **Layout.** A suggested layout in 1 ft squares: tall plants on the north side, each plant's
   squares together, good neighbors side by side, and plant families spread out. Tap a square to
   see how it gets along with its neighbors, or pick a plant and tap squares to plant it.
5. **Planting calendar.** When to start seeds, harden off, plant, sow and expect a harvest, worked
   out from your frost dates.

The **Plant guide** covers each plant stage by stage: what it needs, what to watch for, common
problems with hands-on fixes, and when and how to harvest.

**Today** is the season helper. Mark squares as planted on the Layout page, and Today lists what the
garden needs: watering that goes by recent rain and the forecast, feeding at the right stage, what
to check for as plants grow, and when to pick. The bed map colors each square by what it needs, frost
and heat warnings come from the forecast, and "See another day" previews any date. Reminders stay
inside the app.

**Easy to read.** The look matches the MACSC Recipe Finder: black text on cream, large text, and big
rounded buttons. A strip at the top of every page sets the text size (A, A+, A++) and switches
between light and dark colors. The choice is saved with your garden.

## Run it

In Terminal:

```bash
cd ~/Downloads/garden-app
uv run streamlit run app.py --server.port 8575 --server.headless true --server.address localhost
```

Then open http://localhost:8575 in your browser. `--server.address localhost` keeps it to your
computer. To stop it, press Ctrl+C in Terminal. uv installs Python and everything the app needs the
first time you run it.

Tests: `uv run pytest`

## Your data

- `data/garden.db`: your beds, plant list and layouts, on your computer only (not in git). Delete it
  to start over.
- The ZIP code lookup uses files stored with the app. The only thing that leaves your computer is the
  weather request: the ZIP code's center point, rounded to two decimals, sent to Open-Meteo
  (https://open-meteo.com, free for personal use, data under CC BY 4.0), cached for 3 hours.

## The online version

The same code runs online on Streamlit Community Cloud. It knows where it runs from the browser
address (`garden/mode.py`): at localhost it is the computer version above; anywhere else people sign
in with Google first (`garden/account.py`), and each garden is saved in a Postgres database at Neon
(https://neon.com) under a code made from the person's Google account. The database keeps no email
addresses or names, every query is limited to the signed-in person, and "Delete my garden" on the
Sources and notes page removes everything saved for that account. The computer garden and the online
gardens are separate.

The private settings live in `.streamlit/secrets.toml`, which git ignores, and in the Secrets box of
the app on Streamlit Community Cloud:

```toml
GARDEN_MODE = "online"   # Streamlit Cloud only: always the online version, whatever the address says

[auth]
redirect_uri = "https://raised-bed-planner.streamlit.app/oauth2callback"   # or http://localhost:8577/oauth2callback
cookie_secret = "a long random string"

[auth.google]
client_id = "from Google Cloud"
client_secret = "from Google Cloud"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

[database]
url = "postgresql://... (Neon connection string)"
```

To try the online version on this computer:
`GARDEN_MODE=online uv run streamlit run app.py --server.port 8577 --server.headless true --server.address localhost`.
To check the online database itself: `GARDEN_TEST_NEON=1 uv run pytest -k online_database` (it saves
a throwaway garden and deletes it).

## Where the information comes from

- **Plants:** `data/plants/*.json`, one file per plant, written in plain words from university
  extension services, with at least two sources each (listed in the app's plant guide). The format
  and writing rules are in `docs/PLANT_SCHEMA.md`; check files with
  `uv run python tools/check_data.py --all`. `docs/DATA_REVIEW.md` lists the numbers that were
  estimates or where sources disagreed.
- **Neighbors:** `data/neighbors.json`. Each pairing says why, and how much evidence is behind it:
  shown in research, a practical reason, mixed evidence, or tradition that isn't proven.
- **Pests and diseases:** hands-on fixes first. When that isn't enough, some problems list one of six
  organic options (insecticidal soap, neem or horticultural oil, Bt, kaolin clay, iron phosphate slug
  bait, potassium bicarbonate) with safety notes, from `data/organic.json`. Pyrethrin, spinosad,
  copper, sulfur, diatomaceous earth and homemade sprays are left out on purpose.
- **Zones:** 2023 USDA Plant Hardiness Zone Map ZIP code listings, PRISM Group, Oregon State
  University, used unchanged (`data/location/prism/`).
- **Frost dates:** NOAA U.S. Climate Normals 1991-2020, from the weather station nearest the ZIP
  code (`data/location/frost_stations.csv`).
- **ZIP code locations:** US Census Bureau 2025 Gazetteer (`data/location/zip_points.csv`).
- **Fonts:** Rubik (The Rubik Project Authors) for text and Londrina Solid (The Londrina Solid
  Authors) for headings, both under the SIL Open Font License 1.1. The font files and their licenses
  are kept in `static/fonts/`, so the app never asks Google Fonts or any other server for them. The
  colors and fonts are set in `.streamlit/config.toml`; the dark colors and the text size strip are
  in `garden/look.py`.

Credits and terms for the location data are in `data/location/NOTICE.md`. To rebuild those tables,
run `uv run python tools/build_location_data.py` (it downloads about 56 MB into `data/raw/`, which
stays out of git).
