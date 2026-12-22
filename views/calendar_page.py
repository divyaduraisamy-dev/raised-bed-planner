from datetime import date
from itertools import groupby

import streamlit as st

from garden import plants as P
from garden import schedule as SC
from garden import store, ui

st.title("Planting calendar")

catalog = P.catalog()
place = ui.place()
year = ui.plan_year()
anchors = ui.anchors()

if not place:
    st.info("Add your ZIP code first: the calendar is worked out from your frost dates.", icon=":material/location_on:")
    ui.page_link("where", "Go to Where you garden", icon=":material/arrow_forward:")
    st.stop()
if not anchors:
    st.info(
        "There are no frost dates for your ZIP code yet, so the calendar can't be worked out. You can type "
        "dates on the Where you garden page.",
        icon=":material/edit_calendar:",
    )
    ui.page_link("where", "Go to Where you garden", icon=":material/arrow_forward:")
    st.stop()

ids: list[str] = []
for b in store.list_beds():
    for pid, _ in store.get_layout(b.id, year).values():
        if pid not in ids and pid in catalog:
            ids.append(pid)
source = "your layout"
if not ids:
    ids = [pid for pid in store.get_wishlist() if pid in catalog]
    source = "your list (nothing is laid out yet)"
if not ids:
    st.info("Pick some plants first.", icon=":material/potted_plant:")
    ui.page_link("choose", "Go to What to grow", icon=":material/arrow_forward:")
    st.stop()

f = place.frost
st.write(
    f"For the {year} season, using {source}. Average last spring frost **{anchors['last_frost']:%B %-d}**, "
    f"safe date for tender plants **{anchors['safe_date']:%B %-d}**, average first fall frost "
    f"**{anchors['first_frost']:%B %-d}**."
)
st.caption("Dates are a guide, not a deadline: if a cold snap is in the forecast, wait a few days.")

tasks, warnings = SC.calendar(ids, anchors, catalog)
for w in warnings:
    st.warning(w, icon=":material/schedule:")

KIND_ICONS = {
    "indoors": ":material/potted_plant:",
    "harden": ":material/wb_sunny:",
    "plant": ":material/yard:",
    "sow": ":material/grass:",
    "fall": ":material/eco:",
    "harvest": ":material/shopping_basket:",
    "bloom": ":material/local_florist:",
}
kinds = st.pills(
    "Show",
    list(SC.KIND_LABELS),
    format_func=SC.KIND_LABELS.get,
    selection_mode="multi",
    default=list(SC.KIND_LABELS),
)
upcoming = st.toggle("Hide what's already past", value=date.today().year >= year)
today = date.today()
shown = [t for t in tasks if t.kind in (kinds or []) and (not upcoming or t.end >= today)]
if not shown:
    st.write("Nothing to show with those choices.")

with st.expander("How to do each step", icon=":material/lightbulb:"):
    st.markdown(
        """
- **Start seeds indoors.** Sow in small pots or trays of seed starting mix. A sunny window works; a simple grow
  light a few inches above the seedlings gives sturdier plants.
- **Harden off.** For about a week before planting out, set seedlings outside in a sheltered spot for a few hours,
  a little longer each day, so they get used to sun and wind.
- **Plant in the bed.** Plant on a cloudy day or in the evening and water well. Frost-tender plants wait for the
  safe date.
- **Sow seeds in the bed.** Plant seeds as deep as the packet says and keep the soil damp until they sprout.
  Warm season seeds rot in cold, wet soil, so they wait for warm weather.
- **Buying seedlings instead.** Garden center seedlings skip the indoor steps: plant them on the planting
  out dates. When a plant can go either way, the calendar shows sowing seeds as the other option.
"""
    )

# Tasks with the same dates and kind share one line.
groups: list[tuple[date, date, str, list]] = []
for t in sorted(shown, key=lambda t: (t.start, list(SC.KIND_LABELS).index(t.kind), t.end, t.option)):
    last = groups[-1] if groups else None
    if last and (last[0], last[1], last[2], last[3][0].option) == (t.start, t.end, t.kind, t.option):
        last[3].append(t)
    else:
        groups.append((t.start, t.end, t.kind, [t]))

for (yr, month), month_groups in groupby(groups, key=lambda g: (g[0].year, g[0].month)):
    st.subheader(date(yr, month, 1).strftime("%B %Y"))
    with st.container(border=True):
        for start_d, end_d, kind, items in month_groups:
            left, right = st.columns([1, 3])
            left.markdown(f"**{SC.date_range(start_d, end_d)}**")
            with right:
                st.markdown(f"{KIND_ICONS.get(kind, '')} {SC.group_title(kind, items, catalog)}")
                notes = [(t, t.note) for t in items if t.note]
                for t, note in notes:
                    who = f"{P.plain_name(catalog[t.plant_id])}: " if len(items) > 1 else ""
                    st.caption(f"{who}{note}")

st.divider()
st.caption(
    "How the dates are worked out: each plant's guide gives its planting times in weeks before or after a "
    "frost date, and those are counted from your frost dates. Harvest dates add the plant's usual days to "
    "harvest, which vary with the variety and the weather."
)
