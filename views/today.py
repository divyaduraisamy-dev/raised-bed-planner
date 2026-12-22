from datetime import date, timedelta

import streamlit as st

from garden import plants as P
from garden import season as SE
from garden import store, ui
from garden import weather as W
from garden.bedmap import bed_map

st.title("Today")

catalog = P.catalog()
year = ui.plan_year()
place = ui.place()
beds = store.list_beds()
today = date.today()

if not beds:
    st.info("Add your beds and plan them first. This page then shows what your garden needs each day.",
            icon=":material/grid_view:")
    ui.page_link("beds", "Go to your beds", icon=":material/arrow_forward:")
    st.stop()

day = st.date_input(
    "See another day",
    value=today,
    format="MM/DD/YYYY",
    help="Look ahead or back to see what the garden will need. Nothing changes. Marking things done works for today only.",
)
preview = day != today
if preview:
    st.info(f"Showing {day:%A, %B} {day.day}, {day.year}. This is a preview: weather and the Done buttons are for today only.",
            icon=":material/visibility:")

layouts = {b.id: store.get_layout(b.id, year) for b in beds}
plantings = {b.id: store.get_plantings(b.id, year) for b in beds}
log = store.get_log(since=day - timedelta(days=90))
done_today = {e["task"] for e in log if e["day"] == day}
weather = None
if not preview and place and place.lat is not None:
    weather = W.fetch(place.lat, place.lon)

tasks = SE.tasks_for_day(day, beds, layouts, plantings, log, weather, ui.anchors(), catalog)

if weather and weather.on(day):
    w = weather.on(day)
    week = weather.rain_between(day - timedelta(days=7), day - timedelta(days=1))
    parts = [f"High {w.high_f:.0f} F, low {w.low_f:.0f} F", f"{week:.1f} in of rain in the last week"]
    nxt = weather.on(day + timedelta(days=1))
    if nxt:
        parts.append(f"tomorrow {nxt.rain_in:.1f} in of rain forecast ({nxt.rain_chance or 0}% chance)")
    st.markdown(":material/partly_cloudy_day: " + "; ".join(parts) + ".")
    st.caption("Weather data by [Open-Meteo.com](https://open-meteo.com), for your ZIP code's area.")
elif not preview and place and place.lat is not None:
    st.caption("The weather couldn't be reached just now, so watering goes by the days since you last watered.")
elif not place:
    st.caption("Add your ZIP code on the Where you garden page to get watering that follows the weather.")

if not any(plantings.values()):
    st.info(
        "Nothing is marked as planted yet. When you plant, open the Layout page, tap the squares and mark them "
        "as planted. Until then, this page shows what to start, plant or sow in the coming week.",
        icon=":material/yard:",
    )

for t in tasks:
    if t.kind == "alert":
        st.warning(f"**{t.title}.** {t.detail}", icon=":material/warning:")

ICONS = {
    "water": ":material/water_drop:",
    "feed": ":material/compost:",
    "check": ":material/search:",
    "pick": ":material/shopping_basket:",
    "plant": ":material/yard:",
    "info": ":material/eco:",
}
SECTIONS = [
    ("water", "Water"),
    ("feed", "Feed"),
    ("check", "Check for"),
    ("pick", "Pick"),
    ("plant", "Start, plant or sow this week"),
    ("info", "Finishing up"),
]


def card(t: SE.Task) -> None:
    marked = t.can_mark and t.done
    with st.container(border=True):
        left, right = st.columns([4, 1], vertical_alignment="center")
        with left:
            title = f":gray[~~{t.title}~~]" if marked else f"**{t.title}**"
            st.markdown(f"{ICONS.get(t.kind, '')} {title}")
            if not marked:
                if t.detail:
                    st.write(t.detail)
                if t.items:
                    st.markdown("\n".join(f"- {i.rstrip('.')}" for i in t.items))
        with right:
            if t.can_mark and not preview:
                if marked:
                    if st.button("Undo", key=f"undo:{t.key}", type="tertiary"):
                        store.remove_log(day, t.key)
                        st.rerun()
                elif st.button("Done", key=f"done:{t.key}", icon=":material/check:"):
                    store.add_log(day, t.kind, t.key, t.bed_id, t.plant_id)
                    st.rerun()
            if t.plant_id and st.button("Guide", key=f"guide:{t.key}", type="tertiary", icon=":material/menu_book:"):
                ui.go_to_guide(t.plant_id)


def check_card(group: list[SE.Task]) -> None:
    """All the 'check for' reminders as one walk around the garden, a line per plant."""
    open_ = [t for t in group if not t.done]
    with st.container(border=True):
        left, right = st.columns([4, 1], vertical_alignment="top")
        with left:
            if open_:
                st.markdown(":material/search: **Walk the garden and look for:**")
                lines = []
                for t in open_:
                    p = catalog[t.plant_id]
                    stage = t.detail.split(":", 1)[0].lower()
                    lines.append(f"- **{P.plain_name(p)}** ({stage}): {', '.join(i.rstrip('.') for i in t.items).lower()}")
                st.markdown("\n".join(lines))
                st.caption("Tap a plant's square below, or open its guide, for what each problem looks like and what to do.")
            else:
                st.markdown(":material/search: :gray[~~Walk the garden~~]")
        with right:
            if not preview:
                if open_ and st.button("Done", key="done:check-all", icon=":material/check:"):
                    for t in open_:
                        store.add_log(day, "check", t.key, t.bed_id, t.plant_id)
                    st.rerun()
                if not open_ and st.button("Undo", key="undo:check-all", type="tertiary"):
                    for t in group:
                        store.remove_log(day, t.key)
                    st.rerun()


shown_any = False
for kind, heading in SECTIONS:
    # Things done on an earlier day (fed last week, checked two days ago) drop off the list.
    group = [t for t in tasks if t.kind == kind and (not t.done or not t.can_mark or t.key in done_today)]
    if not group:
        continue
    shown_any = True
    st.subheader(heading)
    if kind == "check":
        check_card(group)
        continue
    for t in group:
        card(t)
if not shown_any:
    st.success("Nothing needs doing today.", icon=":material/check_circle:")

# The beds, colored by what they need -------------------------------------------------------------
if any(plantings.values()):
    st.divider()
    st.subheader("Your beds today")
    names = {b.id: b.name for b in beds}
    bed_id = beds[0].id
    if len(beds) > 1:
        bed_id = st.segmented_control("Bed", list(names), format_func=names.get, default=beds[0].id,
                                      key="today_bed") or beds[0].id
    bed = next(b for b in beds if b.id == bed_id)
    layout, planted = layouts[bed.id], plantings[bed.id]
    status = {sq: SE.STATUS[s] for sq, s in SE.square_status(tasks, bed, layout, planted).items()}
    map_col, info_col = st.columns([3, 2], gap="large")
    with map_col:
        tapped = bed_map(bed, layout, catalog, key=f"today_{bed.id}_{year}", status=status,
                         selected=st.session_state.get("today_sel"))
        if tapped:
            st.session_state["today_sel"] = tapped
            st.rerun()
    chips = "".join(
        f'<span style="background:{bg};color:{fg};padding:2px 8px;border-radius:6px;font-size:13px">{word}</span>'
        for bg, fg, word in [SE.STATUS[k] for k in ("pick", "feed", "check", "water", "fine")] + [("#6e5440", "#f3e9d8", "planned")]
    )
    st.html(f'<div style="display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px">{chips}</div>')
    with info_col:
        sel = st.session_state.get("today_sel")
        cell = layout.get(tuple(sel)) if sel else None
        if cell and cell[0] in catalog:
            p = catalog[cell[0]]
            st.subheader(p["name"])
            pl = planted.get(tuple(sel))
            if pl:
                on, method = pl
                patch = SE.Patch(bed, cell[0], [tuple(sel)], on, method)
                g = SE.growth_days(patch, p, day)
                stage = SE.stage_on(p, g)
                how = "seeds" if method == "seeds" else "seedlings or plants"
                st.write(f"Planted {on:%B} {on.day} as {how}, {(day - on).days} days ago.")
                st.markdown(f"**{stage['name']}.** {stage['what_happens']}")
                if stage.get("care"):
                    st.markdown("\n".join(f"- {c.rstrip('.')}" for c in stage["care"]))
                mine = [t.title for t in tasks if t.bed_id == bed.id and tuple(sel) in t.squares and not t.done]
                if mine:
                    st.caption("Today: " + "; ".join(mine) + ".")
            else:
                st.write("Planned, not marked as planted yet. Mark it on the Layout page when it goes in.")
        else:
            st.write("Tap a square to see how that plant is doing.")
