"""Checks for the planner's logic. Run with: uv run pytest"""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from garden import layout as LY  # noqa: E402
from garden import location as L  # noqa: E402
from garden import plants as P  # noqa: E402
from garden import schedule as SC  # noqa: E402
from garden import schema as S  # noqa: E402
from garden import store  # noqa: E402
from tools import check_data  # noqa: E402


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("GARDEN_DB", str(tmp_path / "garden.db"))
    yield


def test_every_plant_file_passes_the_checker():
    catalog = P.catalog()
    assert set(S.PLANT_IDS) <= set(catalog), "a plant in the starter list has no file"
    for pid in S.PLANT_IDS:
        errors, _ = check_data.check_plant(pid)
        assert not errors, f"{pid}: {errors}"


def test_neighbors_file_passes_the_checker_when_present():
    if not P.NEIGHBORS_FILE.exists():
        pytest.skip("data/neighbors.json not written yet")
    errors, _ = check_data.check_neighbors()
    assert not errors, errors


def test_no_pesticide_products_anywhere():
    for pid, p in P.catalog().items():
        for where, text in check_data.strings(p):
            if where.startswith("sources") or ".organic[" in where:
                continue
            assert not check_data.PRODUCTS.search(text) or check_data.re.search(r"\b(no|never|don't|avoid|without)\b", text, check_data.re.I), f"{pid} {where}"


needs_location = pytest.mark.skipif(not L.data_ready(), reason="run tools/build_location_data.py first")


@needs_location
def test_zip_lookup_gives_zone_and_ordered_frost_dates():
    place = L.lookup("80202")  # Denver
    assert place and place.zone == "6a"
    a = L.anchors(place.frost, 2027)
    assert a["last_frost"] <= a["safe_date"] < a["first_frost"]
    assert place.frost.distance_mi < 25


@needs_location
def test_frost_free_and_unknown_zips():
    assert L.lookup("96813").frost.status == "no_freeze"  # Honolulu
    assert L.anchors(L.lookup("96813").frost, 2027) is None
    assert L.lookup("99999") is None
    assert L.lookup("abcde") is None


@needs_location
def test_po_box_zip_borrows_a_nearby_location():
    place = L.lookup("30301")  # Atlanta PO boxes
    assert place.near_zip and place.near_zip.startswith("303")
    assert place.frost and place.frost.status == "dated"


@needs_location
def test_rare_frost_places_put_the_first_frost_in_the_next_year():
    a = L.anchors(L.lookup("85004").frost, 2027)  # Phoenix
    assert a["first_frost"] > a["safe_date"]


def test_bed_orientation():
    long_north = store.Bed(1, "A", 8, 4, 12, 8, "long")
    short_north = store.Bed(2, "B", 8, 4, 12, 8, "short")
    assert (long_north.cols, long_north.rows) == (8, 4)
    assert (short_north.cols, short_north.rows) == (4, 8)


def test_store_round_trip():
    bed_id = store.add_bed("Bed 1", 8, 4, 12, 8, "long")
    store.set_wish("tomato", 2)
    store.set_layout(bed_id, 2027, {(0, 0): ("tomato", None)})
    assert store.get_wishlist() == {"tomato": 2}
    assert store.get_layout(bed_id, 2027) == {(0, 0): ("tomato", None)}
    store.update_bed(bed_id, "Bed 1", 3, 3, 12, 8, "long")
    store.delete_bed(bed_id)
    assert store.list_beds() == []


def test_suggestion_puts_tall_plants_north_and_keeps_plants_together():
    bed = store.Bed(1, "Bed", 8, 4, 12, 8, "long")
    wishes = {"tomato": 2, "lettuce": 2, "carrot": 2, "zucchini": 4, "pole_bean": 2}
    result = LY.suggest([bed], wishes, P.catalog())
    layout = result.layouts[1]
    assert not result.unplaced
    rows = {pid: [y for (_, y), (q, _) in layout.items() if q == pid] for pid in wishes}
    assert max(rows["tomato"]) == 0 and max(rows["pole_bean"]) == 0
    assert min(rows["lettuce"]) >= 1 and min(rows["carrot"]) >= 1
    for pid in ("tomato", "lettuce", "carrot", "pole_bean"):
        squares = [s for s, (q, _) in layout.items() if q == pid]
        assert any(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a in squares for b in squares), pid
    zucchini = [s for s, (q, _) in layout.items() if q == "zucchini"]
    assert len(zucchini) == 4 and len({layout[s][1] for s in zucchini}) == 1


def test_suggestion_respects_soil_depth():
    shallow = store.Bed(1, "Shallow", 4, 4, 6, 8, "long")
    result = LY.suggest([shallow], {"tomato": 1, "lettuce": 1}, P.catalog())
    assert "tomato" in result.unplaced and "deepest bed" in result.reasons["tomato"]
    assert any(q == "lettuce" for q, _ in result.layouts[1].values())


def test_placing_a_big_plant_replaces_whole_neighbors():
    bed = store.Bed(1, "Bed", 4, 4, 12, 8, "long")
    layout, msg = LY.place(bed, {}, 3, 3, "zucchini")
    assert msg is None and len(layout) == 4  # shifted to fit inside the bed
    layout, _ = LY.place(bed, layout, 3, 3, "lettuce")
    assert list(layout.values()) == [("lettuce", None)]  # the whole zucchini went


def test_shade_note_when_tall_plant_is_south_of_a_sun_lover():
    bed = store.Bed(1, "Bed", 4, 4, 12, 8, "long")
    layout = {(1, 1): ("pepper", None), (1, 2): ("tomato", None)}
    kinds = {n.kind for n in LY.square_notes(bed, layout, 1, 1)}
    assert "shade" in kinds


def test_calendar_dates_follow_the_frost_dates():
    anchors = {"last_frost": date(2027, 4, 30), "safe_date": date(2027, 5, 13), "first_frost": date(2027, 10, 12)}
    catalog = P.catalog()
    tasks, _ = SC.tasks_for("tomato", catalog["tomato"], anchors)
    plant = next(t for t in tasks if t.kind == "plant")
    assert plant.start >= anchors["safe_date"]  # tender plants wait for the safe date
    indoors = next(t for t in tasks if t.kind == "indoors")
    assert indoors.end < anchors["last_frost"]
    garlic, _ = SC.tasks_for("garlic", catalog["garlic"], anchors)
    fall = next(t for t in garlic if t.kind == "fall")
    assert fall.start.month in (9, 10, 11)
    harvest = next(t for t in garlic if t.kind == "harvest")
    assert harvest.start.year == 2028


def test_every_plant_gets_a_calendar():
    anchors = {"last_frost": date(2027, 4, 30), "safe_date": date(2027, 5, 13), "first_frost": date(2027, 10, 12)}
    for pid, p in P.catalog().items():
        tasks, _ = SC.tasks_for(pid, p, anchors)
        assert any(t.kind in ("plant", "sow", "fall") for t in tasks), pid
        assert any(t.kind in ("harvest", "bloom") for t in tasks), pid


def test_unproven_and_shared_pest_pairs_are_not_problems():
    if not P.NEIGHBORS_FILE.exists():
        pytest.skip("data/neighbors.json not written yet")
    bed = store.Bed(1, "Bed", 4, 4, 12, 8, "long")
    # Beans and onions: a chart claim with no evidence behind it.
    lore = LY.square_notes(bed, {(0, 1): ("bush_bean", None), (1, 1): ("onion", None)}, 0, 1)
    assert lore and all(n.kind == "lore" and not n.is_problem for n in lore)
    # Kale and broccoli share pests: worth watching, not a red dot.
    watch = LY.square_notes(bed, {(0, 1): ("kale", None), (1, 1): ("broccoli", None)}, 0, 1)
    assert any(n.kind == "watch" for n in watch) and not any(n.is_problem for n in watch)
    # Lettuce next to zucchini gets smothered: that one is worth fixing.
    avoid = LY.square_notes(bed, {(0, 3): ("lettuce", None), (1, 3): ("zucchini", None)}, 0, 3)
    assert any(n.kind == "avoid" and n.is_problem for n in avoid)


def test_suggestion_ignores_unproven_chart_claims():
    weights = LY.WEIGHT
    assert weights["tradition"] == 0.0 and weights["research"] > weights["mixed"]


def test_organic_options_are_checked_and_linked():
    if not P.ORGANIC_FILE.exists():
        pytest.skip("data/organic.json not written yet")
    errors, _ = check_data.check_organic()
    assert not errors, errors
    options = P.organic()["options"]
    for pid, p in P.catalog().items():
        for pr in p["problems"]:
            for key in pr.get("organic", []):
                assert key in options, f"{pid}: {pr['name']} -> {key}"
            if pr["type"] == "disorder" or "swallowtail" in pr["name"].lower():
                assert not pr.get("organic"), f"{pid}: {pr['name']}"


# The season helper ----------------------------------------------------------------------------
from datetime import timedelta  # noqa: E402

from garden import season as SE  # noqa: E402
from garden.weather import Day, Weather, parse  # noqa: E402

JULY = date(2027, 7, 12)
ANCHORS = {"last_frost": date(2027, 4, 30), "safe_date": date(2027, 5, 13), "first_frost": date(2027, 10, 12)}
BED = store.Bed(1, "Bed 1", 8, 4, 12, 8, "long")
LAYOUT = {(0, 0): ("tomato", None), (1, 0): ("tomato", None), (3, 3): ("lettuce", None)}


def week_of(rain_by_day, high=80, low=60, chance=20):
    return Weather(tuple(Day(JULY + timedelta(days=i), r, chance, high, low) for i, r in zip(range(-7, 3), rain_by_day)))


def run(plantings, log=(), weather=None, day=JULY):
    return SE.tasks_for_day(day, [BED], {1: LAYOUT}, {1: plantings}, list(log), weather, ANCHORS, P.catalog())


def test_weather_parse():
    w = parse({"daily": {"time": ["2027-07-11", "2027-07-12"], "precipitation_sum": [0.5, None],
                         "precipitation_probability_max": [80, 10], "temperature_2m_max": [70, 88],
                         "temperature_2m_min": [55, 66]}})
    assert w.on(date(2027, 7, 12)).high_f == 88 and w.rain_between(date(2027, 7, 11), date(2027, 7, 12)) == 0.5


def test_water_after_dry_days_and_wait_after_rain():
    tomatoes = {(0, 0): (date(2027, 5, 15), "plants"), (1, 0): (date(2027, 5, 15), "plants")}
    dry = run(tomatoes, weather=week_of([0] * 10))
    assert any(t.kind == "water" and t.title.startswith("Water") and not t.done for t in dry)
    wet = run(tomatoes, weather=week_of([0, 0, 0, 0, 0, 0.7, 0, 0, 0, 0]))
    assert any(t.kind == "water" and "can wait" in t.title for t in wet)
    logged = run(tomatoes, log=[dict(day=JULY - timedelta(days=1), task="water:1", kind="water")], weather=week_of([0] * 10))
    assert not any(t.kind == "water" and not t.done for t in logged)


def test_feeding_shows_until_done_and_picking_starts_on_time():
    tomatoes = {(0, 0): (date(2027, 5, 15), "plants")}
    early = run(tomatoes, day=date(2027, 6, 25))  # about 41 days: flowering
    feed = [t for t in early if t.kind == "feed"]
    assert feed and not feed[0].done
    done = run(tomatoes, day=date(2027, 6, 26), log=[dict(day=date(2027, 6, 25), task=feed[0].key, kind="feed")])
    assert all(t.done for t in done if t.kind == "feed")
    assert not any(t.kind == "pick" for t in early)
    assert any(t.kind == "pick" for t in run(tomatoes, day=date(2027, 7, 25)))


def test_frost_warning_for_tender_plants():
    tomatoes = {(0, 0): (date(2027, 5, 15), "plants")}
    cold = run(tomatoes, weather=week_of([0] * 10, low=31))
    assert any(t.kind == "alert" and "Frost" in t.title for t in cold)


def test_nothing_planted_still_lists_this_weeks_planting():
    tasks = SE.tasks_for_day(date(2027, 3, 8), [BED], {1: LAYOUT}, {1: {}}, [], None, ANCHORS, P.catalog())
    assert any(t.kind == "plant" and "tomato" in t.title for t in tasks)


def test_plantings_follow_the_layout():
    bed_id = store.add_bed("Bed", 4, 4, 12, 8, "long")
    store.set_layout(bed_id, 2027, {(0, 0): ("tomato", None)})
    store.set_planted(bed_id, 2027, [(0, 0)], "tomato", date(2027, 5, 15), "plants")
    assert store.get_plantings(bed_id, 2027) == {(0, 0): (date(2027, 5, 15), "plants")}
    store.set_layout(bed_id, 2027, {(0, 0): ("basil", None)})
    assert store.get_plantings(bed_id, 2027) == {}  # the square holds something else now


def test_no_watering_in_cold_weather():
    tomatoes = {(0, 0): (date(2027, 5, 15), "plants")}
    assert not any(t.kind == "water" for t in run(tomatoes, weather=week_of([0] * 10, high=38, low=20)))


# Sign-in and separate gardens ---------------------------------------------------------------------

from garden import account, mode  # noqa: E402


def _sample_garden() -> int:
    store.set_setting("plan_year", 2027)
    bed = store.add_bed("Front", 8, 4, 12, 8, "long")
    store.set_wish("tomato", 2)
    store.set_wish("basil", 1)
    store.set_layout(bed, 2027, {(0, 0): ("tomato", None)})
    store.set_planted(bed, 2027, [(0, 0)], "tomato", date(2027, 5, 20), "plants")
    store.add_log(date(2027, 6, 1), "water", "water:front", bed)
    store.cache_set("weather:test", {"ok": 1})
    return bed


def test_the_computer_version_has_one_owner():
    assert not mode.is_online()
    assert account.owner() == account.LOCAL
    assert mode.is_local_url("http://localhost:8575/today")
    assert mode.is_local_url("http://127.0.0.1:8576")
    assert not mode.is_local_url("https://raised-bed-planner.streamlit.app/")


def test_owner_code_is_stable_and_hides_the_account_number():
    code = account.owner_for("1234567890")
    assert code == account.owner_for("1234567890") != account.owner_for("1234567891")
    assert "1234567890" not in code and code.startswith("g_")


def test_each_owner_sees_only_their_own_garden():
    with account.acting_as("g_alice"):
        bed = _sample_garden()
    with account.acting_as("g_bob"):
        assert store.list_beds() == []
        assert store.get_wishlist() == {}
        assert store.get_setting("plan_year") is None
        assert store.get_layout(bed, 2027) == {}
        assert store.get_plantings(bed, 2027) == {}
        assert store.get_log() == []
        assert store.cache_get("weather:test", 3) is None
        # Bob can't change or remove Alice's bed by its number.
        store.update_bed(bed, "Taken", 2, 2, 6, 2, "short")
        store.delete_bed(bed)
    with account.acting_as("g_alice"):
        assert [b.name for b in store.list_beds()] == ["Front"]
        assert store.get_wishlist() == {"tomato": 2, "basil": 1}  # kept in the order added
        assert store.get_plantings(bed, 2027) == {(0, 0): (date(2027, 5, 20), "plants")}


def test_delete_everything_removes_only_that_owners_garden():
    with account.acting_as("g_alice"):
        _sample_garden()
    with account.acting_as("g_bob"):
        _sample_garden()
        assert store.delete_everything() >= 8
        assert store.list_beds() == [] and store.get_wishlist() == {} and store.get_log() == []
        assert store.get_setting("plan_year") is None
    with account.acting_as("g_alice"):
        assert len(store.list_beds()) == 1 and store.get_setting("plan_year") == 2027


def test_sign_in_packages_are_installed():
    # Streamlit's Google sign-in imports this when someone clicks "Sign in with Google". It needs both
    # Authlib and httpx, which the streamlit[auth] option installs; without httpx the click crashes.
    import authlib.integrations.starlette_client  # noqa: F401
    import httpx  # noqa: F401


def test_online_version_uses_the_online_database_and_needs_sign_in(tmp_path, monkeypatch):
    online_db = tmp_path / "online.db"
    monkeypatch.setenv("GARDEN_MODE", "online")
    monkeypatch.setenv("GARDEN_DATABASE_URL", f"sqlite:///{online_db}")
    assert mode.is_online()
    with pytest.raises(account.NotSignedIn):
        store.list_beds()
    with account.acting_as("g_carol"):
        store.add_bed("Online bed", 4, 4, 12, 8, "long")
    assert online_db.exists()
    monkeypatch.setenv("GARDEN_MODE", "local")
    assert store.list_beds() == []  # the computer garden is separate


def test_no_sql_statement_uses_a_parameter_twice():
    # Postgres can read one parameter used in two places as two types and refuse the statement
    # (SQLite never complains), so each place gets its own name.
    import ast
    import re

    tree = ast.parse((ROOT / "garden" / "store.py").read_text())
    statements = [n.args[0].value for n in ast.walk(tree)
                  if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "q"
                  and n.args and isinstance(n.args[0], ast.Constant)]
    assert len(statements) > 20
    for sql in statements:
        names = re.findall(r"(?<!:):(\w+)", sql)
        assert len(names) == len(set(names)), sql


def test_wishlist_keeps_its_order_when_amounts_change():
    for pid in ("radish", "carrot", "lettuce"):
        store.set_wish(pid, 1)
    store.set_wish("radish", 4)
    store.set_wish("carrot", 0)
    store.set_wish("carrot", 2)
    assert list(store.get_wishlist().items()) == [("radish", 4), ("lettuce", 1), ("carrot", 2)]


@pytest.mark.skipif(not os.environ.get("GARDEN_TEST_NEON"), reason="set GARDEN_TEST_NEON=1 to check the online database")
def test_online_database_round_trip(monkeypatch):
    """Runs the garden steps against the real online database under a throwaway owner, then deletes it."""
    import tomllib
    import uuid

    url = tomllib.loads((ROOT / ".streamlit" / "secrets.toml").read_text())["database"]["url"]
    monkeypatch.setenv("GARDEN_MODE", "online")
    monkeypatch.setenv("GARDEN_DATABASE_URL", url)
    with account.acting_as(f"test_{uuid.uuid4().hex[:12]}"):
        try:
            bed = _sample_garden()
            assert [b.id for b in store.list_beds()] == [bed]
            assert store.get_wishlist() == {"tomato": 2, "basil": 1}
            assert store.get_plantings(bed, 2027) == {(0, 0): (date(2027, 5, 20), "plants")}
            assert store.cache_get("weather:test", 3) == {"ok": 1}
            store.update_bed(bed, "Front", 4, 2, 12, 8, "short")
            assert store.get_layout(bed, 2027) == {(0, 0): ("tomato", None)}
            store.remove_log(date(2027, 6, 1), "water:front")
            assert store.get_log() == []
        finally:
            store.delete_everything()
        assert store.list_beds() == []


# The look (matches the MACSC Recipe Finder) --------------------------------------------------------

import tomllib  # noqa: E402

from garden import look  # noqa: E402


def test_look_matches_the_theme_file_and_the_fonts_are_kept_in_the_app():
    config = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text())
    theme = config["theme"]
    light = look.PALETTES["light"]
    assert theme["backgroundColor"] == light["bg"]
    assert theme["secondaryBackgroundColor"] == light["soft"]
    assert theme["textColor"] == light["fg"]
    # Dark mode finds :gray[...] and :orange[...] words by these exact colors.
    assert theme["grayTextColor"] == look.GRAY_TEXT
    assert theme["orangeTextColor"] == look.ORANGE_TEXT
    assert config["server"]["enableStaticServing"] is True
    families = set()
    for face in theme["fontFaces"]:
        assert face["url"].startswith("app/static/"), "fonts come from this app, not Google Fonts"
        assert (ROOT / face["url"].removeprefix("app/")).is_file(), face["url"]
        families.add(face["family"])
    assert families == {"Rubik", "Londrina Solid"}
    for license_file in ("OFL-Rubik.txt", "OFL-LondrinaSolid.txt"):
        assert "SIL Open Font License" in (ROOT / "static" / "fonts" / license_file).read_text()


def test_page_style_follows_the_text_size_and_colors():
    light = look.page_css("light", "normal")
    dark = look.page_css("dark", "xlarge")
    assert "font-size: 18px" in light and "--bg: #F2EAD3" in light
    assert "font-size: 25px" in dark and "--bg: #000000" in dark
    assert look._rgb("#8A3B12") == "rgb(138, 59, 18)"
    assert look._rgb(look.GRAY_TEXT) in dark


def test_text_size_and_colors_are_saved_with_the_garden():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not at.exception
    assert at.session_state["look_size"] == "normal" and at.session_state["look_mode"] == "light"
    at.segmented_control(key="look_size").set_value("large").run()
    at.button(key="invert").click().run()
    assert not at.exception
    assert store.get_setting("look") == {"mode": "dark", "size": "large"}
    # A new visit picks the saved choice back up.
    again = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert again.session_state["look_size"] == "large" and again.session_state["look_mode"] == "dark"
