"""Raised bed garden: plan your beds step by step, for where you live.

Run it on your computer:
    uv run streamlit run app.py --server.port 8575 --server.headless true --server.address localhost

Online (Streamlit Community Cloud) it asks people to sign in with Google first; see garden/account.py.
"""

import streamlit as st

from garden import account, look, store, ui

st.set_page_config(page_title="Raised bed garden", page_icon=":material/yard:", layout="wide")

# The cream-and-black look and the text size / color strip at the top of every page (garden/look.py).
look.start()

# Online, nothing below runs until someone signs in. On your computer this does nothing.
account.gate()

# Once something is planted, the app opens on Today; until then, on Start here.
in_season = store.any_planted(ui.plan_year())

pages = {
    "today": st.Page("views/today.py", title="Today", icon=":material/today:", default=in_season),
    "start": st.Page("views/start.py", title="Start here", icon=":material/home:", default=not in_season),
    "where": st.Page("views/where.py", title="1. Where you garden", icon=":material/location_on:"),
    "beds": st.Page("views/beds.py", title="2. Your beds", icon=":material/grid_view:"),
    "choose": st.Page("views/choose.py", title="3. What to grow", icon=":material/potted_plant:"),
    "layout": st.Page("views/plan_layout.py", title="4. Layout", icon=":material/dashboard:"),
    "calendar": st.Page("views/calendar_page.py", title="5. Planting calendar", icon=":material/calendar_month:"),
    "guide": st.Page("views/guide.py", title="Plant guide", icon=":material/menu_book:"),
    "about": st.Page("views/about.py", title="Sources and notes", icon=":material/info:"),
}
ui.PAGES.update(pages)

nav = st.navigation(
    {
        "": [pages["today"], pages["start"]],
        "Plan your garden": [pages[k] for k in ("where", "beds", "choose", "layout", "calendar")],
        "Learn": [pages["guide"], pages["about"]],
    }
)
try:
    nav.run()
finally:
    # Drawn after the page, so the checklist shows what the page just saved.
    ui.sidebar()
