import streamlit as st

from garden import store, ui

st.title("Your beds")
st.write(
    "Add each raised bed with its size, soil depth and sun. The app draws it as 1 ft squares with north "
    "at the top, so tall plants can go on the north side."
)

with st.expander("Good to know before you measure", icon=":material/lightbulb:"):
    st.markdown(
        """
- **Width.** Beds 4 ft wide or less let you reach the middle from both sides without stepping on the soil.
- **Depth.** About 12 in of soil suits most vegetables. Carrots and tomatoes like 12 to 18 in.
- **Sun.** Most vegetables need 6 to 8 hours of direct sun a day. Leafy greens get by with less.
- **Which side faces north?** At midday the sun is in the southern sky, so north is the side facing away from it.
  Your phone's compass app can tell you too.
"""
    )

SUN_LABELS = list(store.SUN_CHOICES)
NORTH_LABELS = list(store.NORTH_CHOICES)
DEPTHS = [6, 8, 10, 12, 18, 24]


def bed_form(key: str, bed: store.Bed | None = None, count: int = 0) -> dict | None:
    """The bed fields. Returns the values when the form is submitted."""
    with st.form(key, clear_on_submit=bed is None):
        name = st.text_input("Name", value=bed.name if bed else f"Bed {count + 1}", max_chars=40)
        c1, c2, c3 = st.columns(3)
        length = c1.number_input("Length (ft)", 1, 30, value=bed.length_ft if bed else 8, step=1)
        width = c2.number_input("Width (ft)", 1, 12, value=bed.width_ft if bed else 4, step=1)
        depth = c3.selectbox("Soil depth (in)", DEPTHS, index=DEPTHS.index(bed.depth_in) if bed and bed.depth_in in DEPTHS else 3)
        sun_label = next((k for k, v in store.SUN_CHOICES.items() if bed and v == bed.sun_hours), SUN_LABELS[0])
        sun = st.selectbox("Direct sun on a summer day", SUN_LABELS, index=SUN_LABELS.index(sun_label))
        north_label = next((k for k, v in store.NORTH_CHOICES.items() if bed and v == bed.north), NORTH_LABELS[0])
        north = st.radio(
            "Which side of the bed faces north?",
            NORTH_LABELS,
            index=NORTH_LABELS.index(north_label),
            horizontal=True,
            help="If you're not sure, the app draws a long side as north. You can change it later.",
        )
        if bed:
            st.caption("Changing the size or the north side removes plants that no longer fit.")
        done = st.form_submit_button("Save bed" if bed else "Add bed", type="primary")
    if not done:
        return None
    if not name.strip():
        st.error("Give the bed a name, like Bed 1 or Back fence.")
        return None
    return {
        "name": name.strip(),
        "length_ft": int(length),
        "width_ft": int(width),
        "depth_in": int(depth),
        "sun_hours": store.SUN_CHOICES[sun],
        "north": store.NORTH_CHOICES[north],
    }


@st.dialog("Remove this bed?")
def confirm_remove(bed: store.Bed) -> None:
    st.write(f"{bed.name} and every plant planned in it will be removed. This can't be undone.")
    c1, c2 = st.columns(2)
    if c1.button("Remove bed", type="primary", width="stretch"):
        store.delete_bed(bed.id)
        st.rerun()
    if c2.button("Keep it", width="stretch"):
        st.rerun()


beds = store.list_beds()
for bed in beds:
    with st.container(border=True):
        left, right = st.columns([4, 1], vertical_alignment="center")
        with left:
            st.markdown(f"#### {bed.name}")
            north = {"long": "a long side faces north", "short": "a short side faces north", "unsure": "north side not checked yet"}[bed.north]
            st.write(
                f"{bed.length_ft} by {bed.width_ft} ft ({bed.squares} squares), {bed.depth_in} in of soil, "
                f"{bed.sun_label}, {north}."
            )
            if min(bed.length_ft, bed.width_ft) > 4:
                st.caption("Wider than 4 ft: you may need stepping stones to reach the middle.")
        with right:
            if st.button("Remove", key=f"rm{bed.id}", icon=":material/delete:"):
                confirm_remove(bed)
        with st.expander("Edit"):
            values = bed_form(f"edit{bed.id}", bed)
            if values:
                store.update_bed(bed.id, **values)
                st.rerun()

st.subheader("Add a bed" if beds else "Add your first bed")
values = bed_form("add_bed", None, len(beds))
if values:
    store.add_bed(**values)
    st.rerun()

if beds:
    ui.page_link("choose", "Next: what to grow", icon=":material/arrow_forward:")
