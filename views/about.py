import re

import streamlit as st

from garden import plants as P
from garden import mode, store, ui

st.title("Sources and notes")

st.subheader("Where the advice comes from")
st.write(
    "Each plant's guide is written in plain words from university extension services, the public "
    "gardening advice that land-grant universities publish. Every plant cites at least two sources from "
    "different publishers, listed at the bottom of its guide. Growing times vary with the variety and the "
    "weather, so a seed packet's days to harvest are worth checking too."
)
publishers: dict[str, int] = {}
for p in P.catalog().values():
    for s in p.get("sources", []):
        publishers[s["publisher"]] = publishers.get(s["publisher"], 0) + 1
if publishers:
    st.caption("Publishers cited: " + ", ".join(sorted(publishers)) + ".")

st.subheader("Pests and diseases")
st.write(
    "Every problem starts with hands-on fixes: picking pests off, row covers, spacing for airflow, watering "
    "the soil instead of the leaves, removing sick leaves and choosing resistant varieties. When that isn't "
    "enough, some problems list one of six organic options: insecticidal soap, neem or horticultural oil, "
    "Bt (for caterpillars only), kaolin clay, iron phosphate slug bait and potassium bicarbonate."
)
st.write(
    "Some organic products are left out on purpose. Pyrethrin and spinosad also kill bees and helpful "
    "insects, copper builds up in the soil, and sulfur burns leaves in hot weather. Diatomaceous earth and "
    "homemade sprays are left out too. Swallowtail caterpillars on dill and parsley never get a spray: they "
    "turn into butterflies. If a problem keeps spreading, your local extension office can help you identify "
    "it and decide what to do."
)
safety = P.organic().get("safety", [])
if safety:
    st.markdown("##### Using sprays safely")
    st.markdown("\n".join(f"- {line}" for line in safety))

st.subheader("Neighbors and the evidence labels")
st.markdown(
    f"""
Companion planting charts mix tested advice with garden folklore. Each pairing in this app carries a label:

- {ui.evidence_badge('research')} Trials or studies found the effect.
- {ui.evidence_badge('practical')} A plain physical reason, like shade, space, timing or sharing a trellis.
- {ui.evidence_badge('mixed')} Some studies found an effect and others didn't, or it only works in certain setups.
- {ui.evidence_badge('tradition')} Common in companion planting charts, with little or no evidence behind it.
"""
)

st.subheader("Zones and frost dates")
st.markdown(
    """
- **Hardiness zones:** 2023 USDA Plant Hardiness Zone Map, ZIP code listings, prepared by the PRISM Group at
  Oregon State University ([prism.oregonstate.edu](https://prism.oregonstate.edu/phzm)). The ZIP code
  lists are used unchanged. The official map is at [planthardiness.ars.usda.gov](https://planthardiness.ars.usda.gov).
- **Frost dates:** NOAA National Centers for Environmental Information, U.S. Climate Normals 1991 to 2020,
  from the weather station nearest your ZIP code
  ([ncei.noaa.gov](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals)). The average
  last frost is the date with a 50 percent chance of a later frost; the safe date has a 10 percent chance.
- **ZIP code locations:** US Census Bureau 2025 Gazetteer, ZIP Code Tabulation Areas, used only by
  this app to find the nearest weather station.
"""
)
notice = store.ROOT / "data" / "location" / "NOTICE.md"
found = re.search(r"accessed (\d{1,2} \w+ \d{4})", notice.read_text()) if notice.exists() else None
if found:
    st.caption(f"PRISM Group, Oregon State University, https://prism.oregonstate.edu, accessed {found.group(1)}.")

st.subheader("Weather")
st.write(
    "The Today page uses recent rain, today's temperatures and the forecast to decide when to water and to "
    "warn about frost and heat. Weather data by [Open-Meteo.com](https://open-meteo.com), free for personal "
    "use and shared under the CC BY 4.0 license."
)

st.subheader("Fonts")
st.write(
    "Text is set in Rubik, by The Rubik Project Authors, and headings in Londrina Solid, by The Londrina "
    "Solid Authors. Both are free under the SIL Open Font License 1.1 and are kept with the app, so "
    "your browser doesn't ask any other server for them."
)

st.subheader("Your data")
WEATHER_NOTE = (
    "The weather request sends your ZIP code's center point, rounded to within about a mile, to Open-Meteo, "
    "never an address. Answers are kept for 3 hours, so it isn't asked again on every click."
)
if not mode.is_online():
    st.write(
        "Everything you enter is saved on this computer, in the app's data/garden.db file. The ZIP code lookup "
        "uses files stored with the app. The one thing that leaves your computer is the weather request. "
        + WEATHER_NOTE
    )
else:
    st.write(
        "Your garden is saved so it's there when you come back: your ZIP code with its zone and frost dates, "
        "your beds, your plant list, your layouts, what you marked as planted and the tasks you marked done. "
        "It's kept in the app's database at Neon under a code made from your Google account, so the "
        "database holds no email address or name. Sign-in goes through Google, and the app never sees your "
        "password."
    )
    st.write(
        "The app runs on Streamlit Community Cloud, so what you type goes to its server. The zone and frost "
        "date lookup uses files stored with the app, not an online service. " + WEATHER_NOTE
    )

    @st.dialog("Delete your garden?")
    def confirm_delete() -> None:
        st.write(
            "This deletes your ZIP code, beds, plant list, layouts, plantings and task history from the app's "
            "database. It can't be undone."
        )
        left, right = st.columns(2)
        if left.button("Delete everything", type="primary", icon=":material/delete_forever:", width="stretch"):
            store.delete_everything()
            st.session_state["garden_deleted"] = True
            st.rerun()
        if right.button("Keep my garden", width="stretch"):
            st.rerun()

    if st.session_state.pop("garden_deleted", False):
        st.success("Your garden was deleted. You can start again from Start here.", icon=":material/check:")
    if st.button("Delete my garden", icon=":material/delete:", help="Removes everything this app saved for your account."):
        confirm_delete()
st.caption(f"Plant guide: {len(P.catalog())} plants. Neighbor pairs: {len(P.pairs())}.")
