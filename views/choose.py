import streamlit as st

from garden import plants as P
from garden import store, ui

st.title("What to grow")
st.write(
    "Pick what you'd like to grow and how many squares of each. A square is 1 by 1 ft. The checks under "
    "each plant use your ZIP code and your beds."
)

catalog = P.catalog()
wishes = store.get_wishlist()
beds = store.list_beds()
total = sum(b.squares for b in beds)
picked = sum(wishes.values())

if not ui.place():
    st.info("Add your ZIP code on the Where you garden page to check plants against your season.", icon=":material/location_on:")
if beds:
    msg = f"You've picked **{picked}** of your **{total}** squares."
    if picked > total:
        msg += " That's more than your beds hold, so some won't fit."
    st.markdown(msg)
    st.progress(min(1.0, picked / total) if total else 0.0)
else:
    st.info("Add your beds first to see whether plants fit.", icon=":material/grid_view:")

KINDS = {"vegetable": "Vegetables", "herb": "Herbs", "fruit": "Fruit", "flower": "Helper flowers"}
kinds = st.pills("Show", list(KINDS), format_func=KINDS.get, selection_mode="multi", default=list(KINDS))
season = st.pills("Season", ["cool", "warm"], format_func=P.SEASON_WORDS.get, selection_mode="multi", default=["cool", "warm"])
c1, c2 = st.columns(2)
easy_only = c1.toggle("Easiest for beginners only")
mine_only = c2.toggle("Only what I picked")


def set_squares(pid: str) -> None:
    store.set_wish(pid, int(st.session_state[f"sq_{pid}"]))


shown = [
    (pid, p) for pid, p in catalog.items()
    if p["kind"] in (kinds or [])
    and p["season"] in (season or [])
    and (not easy_only or p["beginner"]["level"] == "easy")
    and (not mine_only or pid in wishes)
]
if not shown:
    st.write("Nothing matches those choices.")

per_row = 3
for start in range(0, len(shown), per_row):
    cols = st.columns(per_row)
    for col, (pid, p) in zip(cols, shown[start:start + per_row]):
        with col, st.container(border=True, height="stretch"):
            st.markdown(f"#### {p['name']}")
            level = p["beginner"]["level"]
            color = {"easy": "green", "moderate": "orange", "challenging": "red"}[level]
            st.markdown(
                f":{color}-badge[{P.LEVEL_WORDS[level]}] :gray-badge[{P.KIND_WORDS[p['kind']]}] "
                f":gray-badge[{P.SEASON_WORDS[p['season']]}]"
            )
            st.write(p["summary"])
            st.caption(f"{P.family_label(p['family_key'])}. {P.spacing_text(p)}")
            for ok, text in ui.fit_checks(pid, p):
                icon = ":material/check:" if ok else ":material/warning:"
                st.markdown(f"{icon} {text}" if ok else f":orange[{icon} {text}]")
            st.number_input(
                "Squares",
                min_value=0,
                max_value=64,
                value=wishes.get(pid, 0),
                step=1,
                key=f"sq_{pid}",
                on_change=set_squares,
                args=(pid,),
                help=f"Each square holds {P.plants_in(p, 1)}.",
            )
            if wishes.get(pid):
                st.caption(f"{wishes[pid]} square{'s' if wishes[pid] != 1 else ''} = {P.plants_in(p, wishes[pid])}")
            if st.button("Read the guide", key=f"guide_{pid}", icon=":material/menu_book:", type="tertiary"):
                ui.go_to_guide(pid)

if wishes and beds:
    ui.page_link("layout", "Next: lay out your beds", icon=":material/arrow_forward:")
