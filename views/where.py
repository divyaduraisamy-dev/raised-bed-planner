from dataclasses import replace
from datetime import date

import streamlit as st

from garden import location as L
from garden import mode, store, ui

st.title("Where you garden")
st.write("Your ZIP code tells the app two different things. Both matter, and they're easy to mix up:")
a, b = st.columns(2)
with a:
    with st.container(border=True):
        st.markdown("#### :material/ac_unit: Hardiness zone")
        st.write(
            "How cold your winters get. It decides which perennials, like thyme, rosemary or strawberries, "
            "live through the winter and come back."
        )
with b:
    with st.container(border=True):
        st.markdown("#### :material/calendar_month: Frost dates")
        st.write(
            "When the last spring frost and the first fall frost usually come. They decide when to plant "
            "vegetables."
        )

if not L.data_ready():
    st.warning(
        "The zone and frost date files aren't on this computer yet. In the project folder, run "
        "`uv run python tools/build_location_data.py`. Until then, you can type your dates below.",
        icon=":material/warning:",
    )

current = ui.place()

with st.form("zip_form"):
    zip_code = st.text_input(
        "Your ZIP code",
        value=current.zip if current else "",
        max_chars=5,
        placeholder="12345",
        help="The 5 digit ZIP code where your garden is. "
        + ("It's saved with your garden." if mode.is_online() else "It stays on this computer."),
    )
    submitted = st.form_submit_button("Look up my zone and frost dates", type="primary")

if submitted:
    found = L.lookup(zip_code) if L.data_ready() else None
    if len(zip_code.strip()) != 5 or not zip_code.strip().isdigit():
        st.error("Type the five digits of your ZIP code.")
    elif found is None:
        st.error("That ZIP code isn't in the lists. Check the digits, or try the ZIP code of your street address.")
    else:
        store.set_setting("place", found.to_dict())
        store.set_setting("plan_year", None)
        current = found
        st.success("Saved.", icon=":material/check:")

if current:
    st.subheader(f"ZIP code {current.zip}")
    f = current.frost
    cols = st.columns(4)
    cols[0].metric("Zone", current.zone or "Not known",
                   help=f"The coldest winter night here averages {current.zone_temps} °F." if current.zone_temps else None)
    if f and f.status in ("dated", "manual"):
        cols[1].metric("Last frost", ui.nice_date(f.last, short=True), help="Average last spring frost.")
        cols[2].metric("Safe date", ui.nice_date(f.safe, short=True), help="Safe to plant frost-tender plants.")
        cols[3].metric("First fall frost", ui.nice_date(f.first, short=True), help="Average first fall frost.")
        st.write(
            f"Half of all years still get a frost after **{ui.nice_date(f.last)}**. By **{ui.nice_date(f.safe)}**, "
            "9 years in 10 are past their last frost, so that's when tomatoes, peppers, basil and other "
            "frost-tender plants go outside. Hardier plants like peas, lettuce and kale go in weeks earlier."
        )
        if f.season_days:
            st.write(f"An average year has about **{f.season_days} frost-free days** here.")
        if f.season_days and f.season_days >= 300:
            st.info(
                "Frost is rare here, so summer heat limits many crops more than frost does. Lettuce, peas and "
                "other cool season crops do best from fall through spring. Your local extension office's "
                "planting calendar has the hot-weather timing.",
                icon=":material/sunny:",
            )
    elif f and f.status == "no_freeze":
        st.info(
            "The nearest weather station almost never records frost, so planting here goes by the seasons, "
            "not frost dates. Grow cool season crops in your cooler months and warm season crops when it's warm. "
            "Your local extension office has a planting calendar for your area. If it gives you dates, type them "
            "below.",
            icon=":material/sunny:",
        )
    elif f and f.status == "too_cold":
        st.warning(
            "At the nearest weather station, frost can come in any month. Plan on cold-hardy crops and row "
            "covers, and ask your local extension office about planting dates. If it gives you dates, type "
            "them below.",
            icon=":material/ac_unit:",
        )
    else:
        st.info("This ZIP code doesn't have a location point, so frost dates couldn't be found. Type them below.")

    credits = []
    if current.zone:
        credits.append(
            "Zone: 2023 USDA Plant Hardiness Zone Map by ZIP code, from the PRISM Group at Oregon State University."
        )
    if current.near_zip:
        credits.append(
            f"ZIP code {current.zip} has no area of its own (it may be a PO box), so its location comes from "
            f"nearby ZIP code {current.near_zip}."
        )
    if f and f.station:
        where = f"the {f.station} weather station, {f.distance_mi:.0f} miles from your ZIP code's center"
        if f.elevation_ft is not None:
            where += f", {f.elevation_ft:,} ft above sea level"
        if f.status == "manual":
            credits.append(f"Frost dates: typed by you. The nearest NOAA station is {where}.")
        else:
            credits.append(f"Frost dates: NOAA 1991 to 2020 records from {where}.")
    for line in credits:
        st.caption(line)
    if f and f.status == "dated":
        st.caption(
            "A garden in a low spot or a valley, or much higher up than the station, can get frost later in "
            "spring and earlier in fall. If your neighbors or extension office know better dates, change them below."
        )

    with st.expander("Change the frost dates", icon=":material/edit_calendar:"):
        year = ui.plan_year()
        anchors = L.anchors(f, year) if f else None
        with st.form("frost_form"):
            c1, c2, c3 = st.columns(3)
            last = c1.date_input("Last spring frost (average)", value=anchors["last_frost"] if anchors else date(year, 4, 30), format="MM/DD/YYYY")
            safe = c2.date_input("Safe date for tender plants", value=anchors["safe_date"] if anchors else date(year, 5, 15), format="MM/DD/YYYY")
            first = c3.date_input("First fall frost (average)", value=anchors["first_frost"] if anchors else date(year, 10, 15), format="MM/DD/YYYY")
            save = st.form_submit_button("Use these dates")
        if save:
            if not (last <= safe < first):
                st.error("The safe date should be on or after the last frost, and both should come before the first fall frost.")
            else:
                base = f or L.Frost(status="manual")
                new = replace(base, status="manual", last=f"{last:%m/%d}", safe=f"{safe:%m/%d}", first=f"{first:%m/%d}",
                              season_days=(first - last).days)
                store.set_setting("place", replace(current, frost=new).to_dict())
                st.rerun()
        if f and f.status == "manual" and L.data_ready() and st.button("Go back to the NOAA dates"):
            found = L.lookup(current.zip)
            if found:
                store.set_setting("place", found.to_dict())
                st.rerun()

    this_year = date.today().year
    years = [this_year, this_year + 1]
    plan = ui.plan_year()
    choice = st.radio(
        "Which season are you planning?",
        years,
        index=years.index(plan) if plan in years else 1,
        horizontal=True,
        help="The calendar and layout are saved for each season.",
    )
    if choice != plan:
        store.set_setting("plan_year", int(choice))
        st.rerun()

    ui.page_link("beds", "Next: your beds", icon=":material/arrow_forward:")
