import streamlit as st

from garden import ui

st.title("Plan your raised bed garden")
st.write(
    "This app walks you through planning raised beds one step at a time. It works out when to plant "
    "where you live, how many plants fit in each square foot, which plants make good neighbors, and "
    "what each plant needs as it grows."
)

DESCRIPTIONS = {
    "where": "Your ZIP code gives your hardiness zone and your frost dates.",
    "beds": "Add each bed's size, soil depth and sun.",
    "choose": "Pick what you'd like to grow. The app flags anything that won't suit your beds or season.",
    "layout": "Get a suggested layout, then move things around. Tap a square to see how its neighbors get along.",
    "calendar": "See when to start seeds, plant, sow and expect a harvest.",
}

for i, (name, label, done, detail) in enumerate(ui.status(), start=1):
    with st.container(border=True):
        left, right = st.columns([4, 1], vertical_alignment="center")
        with left:
            icon = ":material/check_circle:" if done else ":material/radio_button_unchecked:"
            st.markdown(f"#### {icon} {i}. {label}")
            st.write(DESCRIPTIONS[name])
            st.caption(detail)
        with right:
            ui.page_link(name, "Open" if done else "Start", icon=":material/arrow_forward:")

st.info(
    "Once something is in the ground, mark it as planted on the Layout page. The **Today** page then tells you "
    "when to water (going by the weather), feed, check for pests and pick.",
    icon=":material/today:",
)

with st.expander("How the planning works"):
    st.markdown(
        """
- **Square feet.** Each bed is drawn as a grid of 1 by 1 ft squares, the usual way to plan raised beds.
  Every plant has its own number per square: one tomato, four lettuces, sixteen carrots.
- **North at the top.** Tall plants go on the north side of a bed, so they don't shade the shorter ones.
- **Two kinds of "where you live".** Your hardiness zone is about how cold your winters get, which decides
  whether plants like rosemary or strawberries come back each year. Your frost dates decide when to plant
  vegetables.
- **Honest neighbors.** Companion planting charts mix tested advice with garden folklore. Each pairing here
  says how much evidence is behind it.
"""
    )
