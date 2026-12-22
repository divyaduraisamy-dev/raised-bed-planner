"""What the garden needs on a given day: water, feed, check, pick, and what to plant this week.

Everything here is worked out from what you marked as planted (and when), each plant's guide
(stages, feeding steps, problems, days to harvest), your done log and, for today only, the weather.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from . import plants as P
from . import schedule as SC
from .layout import lname
from .store import Bed, Layout
from .weather import Weather

# How many days a raised bed can usually go between good soakings, by the thirstiest plant in it.
WATER_EVERY = {"high": 2, "medium": 3, "low": 4}
SOAKING_IN = 0.5  # rain that counts as a good watering
HOT_F = 85
VERY_HOT_F = 90
FROST_F = 34
YOUNG_DAYS = 14  # newly planted: keep the top of the soil damp
COOL_F = 45  # below this high, plants use little water: no watering reminders


@dataclass
class Patch:
    """One plant's squares in a bed, planted on the same day the same way."""

    bed: Bed
    plant_id: str
    squares: list[tuple[int, int]]
    planted_on: date
    method: str  # "seeds" or "plants"


@dataclass
class Task:
    kind: str  # water, feed, check, pick, plant, alert, info
    key: str  # stable id for the done log
    title: str
    detail: str = ""
    items: list[str] = field(default_factory=list)
    bed_id: int | None = None
    plant_id: str | None = None
    squares: list[tuple[int, int]] = field(default_factory=list)
    done: bool = False
    can_mark: bool = True


def patches(beds: list[Bed], layouts: dict[int, Layout], plantings: dict[int, dict], catalog: dict) -> list[Patch]:
    out: dict[tuple, Patch] = {}
    for bed in beds:
        for square, (on, method) in sorted(plantings.get(bed.id, {}).items(), key=lambda kv: (kv[0][1], kv[0][0])):
            cell = layouts.get(bed.id, {}).get(square)
            if not cell or cell[0] not in catalog:
                continue
            key = (bed.id, cell[0], on, method)
            if key not in out:
                out[key] = Patch(bed, cell[0], [], on, method)
            out[key].squares.append(square)
    return list(out.values())


def seedling_age(p: dict) -> int:
    """About how old a nursery or homegrown seedling is when it goes in the bed."""
    si = p["planting"].get("start_indoors")
    if si:
        return round(sum(si["weeks_before_last_frost"]) / 2 * 7)
    return 28


def growth_days(patch: Patch, p: dict, day: date) -> int:
    """Days along, counted the way the plant's guide counts them (from sowing or from planting out)."""
    d = (day - patch.planted_on).days
    counted = p["days_to_harvest"]["from"]
    if counted == "sowing" and patch.method == "plants":
        d += seedling_age(p)
    elif counted == "transplant" and patch.method == "seeds":
        d -= seedling_age(p)
    return d


def stage_on(p: dict, gdays: int) -> dict:
    current = p["stages"][0]
    for st in p["stages"]:
        if st["day"] <= max(gdays, 0):
            current = st
    return current


def where(patch: Patch) -> str:
    n = len(patch.squares)
    return f"{patch.bed.name}, {n} square{'s' if n != 1 else ''}"


def _logged(log: list[dict], task: str, since: date, until: date) -> bool:
    return any(e["task"] == task and since <= e["day"] <= until for e in log)


def _last_logged(log: list[dict], task: str, before: date) -> date | None:
    days = [e["day"] for e in log if e["task"] == task and e["day"] <= before]
    return max(days) if days else None


def water_tasks(bed: Bed, bed_patches: list[Patch], day: date, log: list[dict], weather: Weather | None,
                catalog: dict) -> list[Task]:
    # Plants resting through winter don't need watering reminders.
    bed_patches = [pt for pt in bed_patches
                   if not any(w in stage_on(catalog[pt.plant_id], growth_days(pt, catalog[pt.plant_id], day))["key"]
                              for w in ("winter", "dormant"))]
    if not bed_patches:
        return []
    key = f"water:{bed.id}"
    need = max((catalog[pt.plant_id]["water"]["need"] for pt in bed_patches),
               key=lambda n: ["low", "medium", "high"].index(n))
    every = WATER_EVERY[need]
    today = weather.on(day) if weather else None
    if today and today.high_f is not None and today.high_f < COOL_F:
        return []
    hot = bool(today and today.high_f is not None and today.high_f >= HOT_F)
    if hot:
        every = max(1, every - 1)
    squares = [s for pt in bed_patches for s in pt.squares]
    if _logged(log, key, day, day):
        return [Task("water", key, f"Water {bed.name}", "Done for today.", bed_id=bed.id, squares=squares, done=True)]

    last_watered = _last_logged(log, key, day - timedelta(days=1))
    last_rain = weather.last_soaking(day, SOAKING_IN) if weather else None
    known = [d for d in (last_watered, last_rain) if d]
    # New plantings get watered in, so the latest planting day counts as a watering too.
    last = max(known + [max(pt.planted_on for pt in bed_patches)])
    since = (day - last).days
    reasons = []
    if weather:
        rain_2 = weather.rain_between(day - timedelta(days=2), day - timedelta(days=1))
        if rain_2 >= SOAKING_IN:
            return [Task("water", key, f"{bed.name} can wait", f"{rain_2:.1f} in of rain fell in the last two days. "
                         "Push a finger into the soil: water only if it's dry an inch down.", bed_id=bed.id,
                         can_mark=False, done=True)]
        soon = [x for x in (weather.on(day), weather.on(day + timedelta(days=1))) if x]
        coming = round(sum(x.rain_in for x in soon), 2)
        likely = max((x.rain_chance or 0) for x in soon) if soon else 0
        if since >= every and coming >= 0.25 and likely >= 60 and not hot:
            return [Task("water", key, f"{bed.name} can wait for the rain", f"About {coming:.1f} in of rain is likely "
                         "by tomorrow. If it doesn't come, water tomorrow.", bed_id=bed.id, can_mark=False, done=True)]
        reasons.append(f"{weather.rain_between(day - timedelta(days=7), day - timedelta(days=1)):.1f} in of rain in the last week")
    if since >= every:
        if known:
            reasons.insert(0, f"{since} days since the last good watering or soaking rain")
        else:
            reasons.insert(0, "no watering logged yet")
        detail = "Water slowly at the base until the soil is damp about 6 inches down. " + "; ".join(reasons).capitalize() + "."
        if hot:
            detail += f" It's a hot day (high {today.high_f:.0f} F), so water in the morning."
        return [Task("water", key, f"Water {bed.name}", detail, bed_id=bed.id, squares=squares)]

    young = [pt for pt in bed_patches if (day - pt.planted_on).days < YOUNG_DAYS]
    if young:
        rained = weather.rain_between(day - timedelta(days=1), day) if weather else 0.0
        lkey = f"water-light:{bed.id}"
        done = _logged(log, lkey, day, day)
        if rained < 0.1:
            names = ", ".join(sorted({lname(catalog[pt.plant_id], True) for pt in young}))
            return [Task("water", lkey, f"Water new plantings in {bed.name} lightly",
                         f"New {names} need the top of the soil kept damp until they're growing well.",
                         bed_id=bed.id, squares=[s for pt in young for s in pt.squares], done=done)]
    return []


def plant_tasks(patch: Patch, day: date, log: list[dict], catalog: dict) -> list[Task]:
    p = catalog[patch.plant_id]
    g = growth_days(patch, p, day)
    stage = stage_on(p, g)
    base = f"{patch.bed.id}:{patch.plant_id}:{patch.planted_on.isoformat()}"
    tasks: list[Task] = []
    name = P.plain_name(p)

    for step in p["feeding"]["steps"]:
        if step["stage"] == stage["key"] and step["stage"] != "planting":
            k = f"feed:{base}:{stage['key']}"
            tasks.append(Task("feed", k, f"Feed the {lname(p, True)}", step["what"], bed_id=patch.bed.id,
                              plant_id=patch.plant_id, squares=patch.squares,
                              done=_logged(log, k, patch.planted_on, day)))
            break

    d0, d1 = p["days_to_harvest"]["days"]
    end = d1 + 7 * p.get("harvest_weeks", 4)
    finished = g > end and p["life_cycle"] == "annual"
    # What to look for now: the problems this stage is known for, or the stage's own watch list.
    look = [] if finished else [pr["name"] for pr in p["problems"] if stage["key"] in pr["stages"]]
    if not finished and not look:
        look = list(stage.get("watch_for", []))
    if look:
        k = f"check:{base}:{stage['key']}"
        tasks.append(Task("check", k, f"Check the {lname(p, True)}", f"{stage['name']}: {stage['what_happens']}",
                          items=look[:3], bed_id=patch.bed.id, plant_id=patch.plant_id, squares=patch.squares,
                          done=_logged(log, k, day - timedelta(days=3), day)))

    if p["kind"] != "flower" and d0 <= g <= end:
        k = f"pick:{base}"
        title = f"Pick {lname(p, True)}" if g >= d1 else f"{name} may be ready: take a look"
        tasks.append(Task("pick", k, title, p["harvest"]["how"], items=p["harvest"]["signs"], bed_id=patch.bed.id,
                          plant_id=patch.plant_id, squares=patch.squares,
                          done=_logged(log, k, day - timedelta(days=1), day)))
    elif p["kind"] != "flower" and g > end and p["life_cycle"] == "annual":
        k = f"finish:{base}"
        tasks.append(Task("info", k, f"The {lname(p, True)} are probably finished",
                          "Once they stop producing, pull them, add a little compost, and sow something quick or "
                          "a fall crop in the space.", bed_id=patch.bed.id, plant_id=patch.plant_id,
                          squares=patch.squares, done=_logged(log, k, patch.planted_on, day)))
    return tasks


def weather_alerts(patches_: list[Patch], day: date, weather: Weather | None, catalog: dict) -> list[Task]:
    if not weather or not patches_:
        return []
    out = []
    tender = sorted({lname(catalog[pt.plant_id], True) for pt in patches_ if catalog[pt.plant_id]["frost"] == "tender"})
    nights = [x for x in (weather.on(day), weather.on(day + timedelta(days=1))) if x and x.low_f is not None]
    cold = min(nights, key=lambda x: x.low_f) if nights else None
    if cold and cold.low_f <= FROST_F and tender:
        when = "tonight" if cold.day == day else "tomorrow night"
        out.append(Task("alert", f"frost:{cold.day}", f"Frost is possible {when} (low near {cold.low_f:.0f} F)",
                        f"Cover the {', '.join(tender)} with an old sheet or row cover before dark, and pick anything "
                        "that's ripe.", can_mark=False))
    today = weather.on(day)
    if today and today.high_f is not None and today.high_f >= VERY_HOT_F:
        out.append(Task("alert", f"heat:{day}", f"Hot day (high {today.high_f:.0f} F)",
                        "Water in the morning, not at midday, and check seedlings and leafy greens in the afternoon. "
                        "Wilting at midday is normal if plants perk up by evening.", can_mark=False))
    return out


def calendar_tasks(beds: list[Bed], layouts: dict[int, Layout], plantings: dict[int, dict], day: date,
                   anchors: dict | None, log: list[dict], catalog: dict) -> list[Task]:
    """Starting, hardening off, planting and sowing that falls in the next week."""
    if not anchors:
        return []
    planned: list[str] = []
    planted: set[str] = set()
    for b in beds:
        lay = layouts.get(b.id, {})
        for pid, _ in lay.values():
            if pid not in planned:
                planned.append(pid)
        for sq in plantings.get(b.id, {}):
            if sq in lay:
                planted.add(lay[sq][0])
    tasks, _ = SC.calendar(planned, anchors, catalog)
    out = []
    week = day + timedelta(days=7)
    for t in tasks:
        if t.kind in ("harvest", "bloom") or t.end < day or t.start > week:
            continue
        if t.plant_id in planted and t.kind != "fall":
            continue
        k = f"cal:{t.kind}:{t.plant_id}:{t.start.isoformat()}"
        note = t.note
        if t.kind in ("plant", "sow", "fall"):
            note = (note + " Then mark the squares as planted on the Layout page.").strip()
        out.append(Task("plant", k, t.title, f"{SC.date_range(t.start, t.end)}. {note}".strip(), plant_id=t.plant_id,
                        done=_logged(log, k, t.start - timedelta(days=30), day)))
    return out


def tasks_for_day(day: date, beds: list[Bed], layouts: dict[int, Layout], plantings: dict[int, dict],
                  log: list[dict], weather: Weather | None, anchors: dict | None, catalog: dict | None = None) -> list[Task]:
    catalog = catalog or P.catalog()
    all_patches = [pt for pt in patches(beds, layouts, plantings, catalog) if pt.planted_on <= day]
    tasks = weather_alerts(all_patches, day, weather, catalog)
    for bed in beds:
        tasks += water_tasks(bed, [pt for pt in all_patches if pt.bed.id == bed.id], day, log, weather, catalog)
    for pt in all_patches:
        tasks += plant_tasks(pt, day, log, catalog)
    tasks += calendar_tasks(beds, layouts, plantings, day, anchors, log, catalog)
    return tasks


# Square colors on the Today map: the most urgent need wins.
STATUS = {
    "pick": ("#D3EBC0", "#27500A", "pick"),
    "feed": ("#FBE3B0", "#633806", "feed"),
    "check": ("#F7D9C8", "#791F1F", "check"),
    "water": ("#CFE3F5", "#0C447C", "water"),
    "fine": ("#EFEBDD", "#3B3A30", "fine"),
}
ORDER = ["pick", "feed", "check", "water"]


def square_status(tasks: list[Task], bed: Bed, layout: Layout, planted: dict) -> dict[tuple[int, int], str]:
    out: dict[tuple[int, int], str] = {}
    for sq in planted:
        if sq in layout:
            out[sq] = "fine"
    for kind in reversed(ORDER):
        for t in tasks:
            if t.kind == kind and t.bed_id == bed.id and not t.done:
                for sq in t.squares:
                    if sq in out:
                        out[sq] = kind
    return out
