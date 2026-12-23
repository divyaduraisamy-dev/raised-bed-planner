from datetime import date

import streamlit as st

from garden import layout as LY
from garden import plants as P
from garden import store, ui
from garden.bedmap import bed_map

st.title("Layout")

catalog = P.catalog()
beds = store.list_beds()
wishes = {pid: n for pid, n in store.get_wishlist().items() if pid in catalog}
year = ui.plan_year()
place = ui.place()
zone = place.zone_number if place else None

if not beds:
    st.info("Add a bed first.", icon=":material/grid_view:")
    ui.page_link("beds", "Go to your beds", icon=":material/arrow_forward:")
    st.stop()

st.write(
    f"Your plan for the {year} season. Tap **Suggest a layout** to place everything on your list, then "
    "change whatever you like: pick a plant below and tap squares to plant it, or tap a square to see "
    "how it gets along with its neighbors."
)


@st.dialog("Replace your plan?")
def confirm_suggest() -> None:
    st.write("A new suggestion replaces the plants in all your beds for this season.")
    c1, c2 = st.columns(2)
    if c1.button("Replace", type="primary", width="stretch"):
        run_suggestion()
        st.rerun()
    if c2.button("Keep my plan", width="stretch"):
        st.rerun()


@st.dialog("Clear this bed?")
def confirm_clear(bed: store.Bed) -> None:
    st.write(f"Every plant in {bed.name} for this season will be removed.")
    c1, c2 = st.columns(2)
    if c1.button("Clear bed", type="primary", width="stretch"):
        store.set_layout(bed.id, year, {})
        st.session_state.pop("selected", None)
        st.rerun()
    if c2.button("Keep it", width="stretch"):
        st.rerun()


def run_suggestion() -> None:
    result = LY.suggest(beds, wishes, catalog)
    for b in beds:
        store.set_layout(b.id, year, result.layouts[b.id])
    st.session_state["unplaced"] = (result.unplaced, result.reasons)
    st.session_state.pop("selected", None)


# Which bed -------------------------------------------------------------------------------
names = {b.id: b.name for b in beds}
if len(beds) > 1:
    bed_id = st.segmented_control("Bed", list(names), format_func=names.get, default=beds[0].id, key="bed_choice")
    bed_id = bed_id or beds[0].id
else:
    bed_id = beds[0].id
bed = next(b for b in beds if b.id == bed_id)
layout = store.get_layout(bed.id, year)
if st.session_state.get("selected_bed") != bed.id:
    st.session_state["selected_bed"] = bed.id
    st.session_state.pop("selected", None)

# A row that wraps, so the buttons keep their full labels at any text size.
actions = st.container(horizontal=True, wrap=True, gap="small")
has_plan = any(store.get_layout(b.id, year) for b in beds)
if actions.button("Suggest a layout", type="primary", icon=":material/auto_awesome:", disabled=not wishes,
             help=None if wishes else "Pick plants on the What to grow page first."):
    if has_plan:
        confirm_suggest()
    else:
        run_suggestion()
        st.rerun()
if actions.button("Clear this bed", icon=":material/layers_clear:", disabled=not layout):
    confirm_clear(bed)

# What a tap does ---------------------------------------------------------------------------
tools = ["look"] + list(wishes) + ["other", "remove"]
labels = {"look": "See details", "other": "Other plant", "remove": "Remove"}
tool = st.pills(
    "Tap a square to",
    tools,
    format_func=lambda t: labels.get(t) or P.plain_name(catalog[t]),
    default="look",
    key="tool",
)
tool = tool or "look"
other = None
if tool == "other":
    others = [pid for pid in catalog if pid not in wishes]
    other = st.selectbox("Plant", others, format_func=lambda pid: catalog[pid]["name"]) if others else None

map_col, info_col = st.columns([3, 2], gap="large")

# Squares with something to check get a red dot.
warn: set[tuple[int, int]] = set()
for (x, y), (pid, _gid) in layout.items():
    p = catalog.get(pid)
    if p and (not LY.depth_ok(p, bed) or not LY.sun_ok(p, bed)):
        warn.add((x, y))
    elif any(n.is_problem for n in LY.square_notes(bed, layout, x, y, catalog)):
        warn.add((x, y))

with map_col:
    planted_here = store.get_plantings(bed.id, year)
    tapped = bed_map(bed, layout, catalog, key=f"bedmap_{bed.id}_{year}", selected=st.session_state.get("selected"),
                     warn=warn, planted=set(planted_here))
    if tapped:
        st.session_state["selected"] = tapped
        planting = other if tool == "other" else tool
        if tool == "remove":
            store.set_layout(bed.id, year, LY.remove_at(layout, tapped))
        elif planting and planting not in ("look", "remove"):
            new, problem = LY.place(bed, layout, tapped[0], tapped[1], planting, catalog)
            if problem:
                st.toast(problem, icon=":material/warning:")
            else:
                store.set_layout(bed.id, year, new)
        st.rerun()

with info_col:
    sel = st.session_state.get("selected")
    cell = layout.get(tuple(sel)) if sel else None
    if sel and cell and cell[0] in catalog:
        p = catalog[cell[0]]
        squares = LY.squares_of(layout, tuple(sel))
        st.subheader(p["name"])
        if len(squares) > 1:
            st.write(f"One plant here, filling {len(squares)} squares. It needs about {p['spacing']['inches_apart']} in of room on each side.")
        else:
            st.write(f"{P.plants_in(p, 1).capitalize()} in this square, about {p['spacing']['inches_apart']} in apart.")
        if P.height_class(p) == "tall":
            st.caption("Tall plant: it belongs on the north side of the bed." + (f" {p['size']['trellis']}" if p["size"].get("trellis") else ""))
        notes = LY.square_notes(bed, layout, sel[0], sel[1], catalog)
        if not LY.depth_ok(p, bed):
            notes.insert(0, LY.Note("depth", f"{p['plural']} need at least {p['depth_in']['min']} in of soil, and this bed is {bed.depth_in} in deep."))
        if not LY.sun_ok(p, bed):
            notes.insert(0, LY.Note("sun", f"{p['plural']} need about {p['sun']['min_hours']} hours of direct sun, and this bed gets about {bed.sun_hours}."))
        if notes:
            for note in notes:
                ui.show_note(note)
        else:
            st.write("No neighbor notes for this square.")
        # In the ground yet? ---------------------------------------------------------------
        st.markdown("##### Planted")
        same = [s for s, c in layout.items() if c[0] == cell[0]]
        pl = planted_here.get(tuple(sel))
        if pl:
            on, method = pl
            how = "seeds" if method == "seeds" else "seedlings or plants"
            st.write(f"Planted {on:%B} {on.day} as {how}.")
            if st.button("Not planted after all", key=f"unplant_{bed.id}_{sel[0]}_{sel[1]}", type="tertiary"):
                store.set_planted(bed.id, year, squares, cell[0], None)
                st.rerun()
        else:
            methods = p["planting"]["methods"]
            seeds_first = methods[0] == "direct_sow"
            with st.form(f"plant_{bed.id}_{sel[0]}_{sel[1]}", border=False):
                on = st.date_input("Planted on", value=date.today(), format="MM/DD/YYYY")
                choices = ["Seeds", "Seedlings or plants"]
                what = st.radio("What went in", choices, index=0 if seeds_first else 1, horizontal=True)
                every = False
                if len(same) > len(squares):
                    every = st.checkbox(f"All {len(same)} {p['short'].lower()} squares in this bed", value=True)
                if st.form_submit_button("Mark as planted", icon=":material/yard:"):
                    store.set_planted(bed.id, year, same if every else squares, cell[0], on,
                                      "seeds" if what == "Seeds" else "plants")
                    st.rerun()
            st.caption("Once something is planted, the Today page tells you when to water, feed, check and pick it.")
        if st.button("Read the plant guide", icon=":material/menu_book:", type="tertiary"):
            ui.go_to_guide(cell[0])
    elif sel:
        st.subheader("Empty square")
        st.write("Pick a plant under **Tap a square to**, then tap this square to plant it.")
    else:
        st.subheader("Tap a square")
        st.write("Tap any square on the bed to see what's there and how it gets along with its neighbors.")

st.caption(
    "The number in each square is how many plants it holds. A red dot means there's something to check: "
    "tap the square to see what. A green dot means it's planted. Colors show plant families."
)
ui.legend(sorted({catalog[pid]["family_key"] for pid, _ in layout.values() if pid in catalog}))

# The whole bed -------------------------------------------------------------------------------
st.divider()
st.subheader(f"About {bed.name}")
counts = LY.counts(layout, catalog)
if counts:
    st.write(", ".join(f"{catalog[pid]['name']}: {P.plants_in(catalog[pid], n)} in {n} square{'s' if n != 1 else ''}"
                       for pid, n in counts.items() if pid in catalog) + ".")
    free = bed.squares - len(layout)
    if free:
        st.caption(f"{free} square{'s' if free != 1 else ''} still empty.")

unplaced = st.session_state.get("unplaced")
if unplaced and unplaced[0]:
    lines = [f"- {catalog[pid]['name']}: {n} square{'s' if n != 1 else ''} didn't fit, because {unplaced[1].get(pid, 'there was no room')}."
             for pid, n in unplaced[0].items() if pid in catalog]
    st.warning("Not everything on your list fit:\n" + "\n".join(lines), icon=":material/warning:")

if wishes:
    placed_all: dict[str, int] = {}
    for b in beds:
        for pid, _ in store.get_layout(b.id, year).values():
            placed_all[pid] = placed_all.get(pid, 0) + 1
    missing = {pid: n - placed_all.get(pid, 0) for pid, n in wishes.items() if n > placed_all.get(pid, 0)}
    if missing and not unplaced:
        st.caption("Still to place from your list: " + ", ".join(f"{catalog[pid]['name']} ({n})" for pid, n in missing.items()) + ".")

notes = LY.bed_notes(bed, layout, zone, catalog)
sections = [
    ("Worth fixing", [n for n in notes if n.is_problem]),
    ("Good neighbors in this bed", [n for n in notes if n.kind == "good"]),
    ("Share pests: keep an eye on both", [n for n in notes if n.kind == "watch"]),
    ("Garden lore, not proven", [n for n in notes if n.kind == "lore"]),
    ("Good to know", [n for n in notes if n.kind in ("perennial", "family")]),
]
for title, group in sections:
    if group:
        st.markdown(f"##### {title}")
        for n in group:
            ui.show_note(n)
if layout and not any(n.is_problem for n in notes):
    st.caption("Nothing to fix in this bed.")

if has_plan:
    ui.page_link("calendar", "Next: your planting calendar", icon=":material/arrow_forward:")
