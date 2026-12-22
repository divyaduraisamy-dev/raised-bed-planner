"""The planting calendar: when to start seeds, harden off, plant, sow and expect a harvest.

Every date comes from the plant's timing (weeks before or after a frost date, see
docs/PLANT_SCHEMA.md) and the gardener's own frost dates for the season.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from . import plants as P
from .layout import lname

KIND_LABELS = {
    "indoors": "Start seeds indoors",
    "harden": "Harden off",
    "plant": "Plant",
    "sow": "Sow outside",
    "fall": "Fall planting",
    "harvest": "Harvest",
    "bloom": "Flowers",
}


@dataclass
class Task:
    start: date
    end: date
    plant_id: str
    kind: str  # indoors, harden, plant, sow, fall, harvest, bloom
    title: str
    note: str = ""
    option: bool = False  # another way to do a task on the list (sow seeds instead of planting seedlings)


def weeks(anchor: date, w: int) -> date:
    return anchor + timedelta(weeks=w)


def window(anchors: dict[str, date], spec: dict | None) -> tuple[date, date] | None:
    if not spec:
        return None
    a = anchors[spec["anchor"]]
    return weeks(a, spec["weeks"][0]), weeks(a, spec["weeks"][1])


def _plant_title(p: dict, methods: list[str]) -> str:
    if "cloves" in methods:
        return f"Plant {lname(p)} cloves"
    if "sets" in methods:
        return f"Plant {lname(p)} sets or seedlings"
    if "transplant" in methods:
        return f"Plant {lname(p)} seedlings"
    return f"Plant {lname(p)} plants"


def tasks_for(pid: str, p: dict, anchors: dict[str, date]) -> tuple[list[Task], list[str]]:
    """Calendar tasks for one plant, and warnings about the season."""
    pl = p["planting"]
    methods = pl.get("methods", [])
    tasks: list[Task] = []
    warnings: list[str] = []
    name = p["name"]
    days = p["days_to_harvest"]["days"]
    first_frost = anchors["first_frost"]
    tender = p["frost"] == "tender"

    sown_indoors = None
    if pl.get("start_indoors"):
        a, b = pl["start_indoors"]["weeks_before_last_frost"]
        sown_indoors = (weeks(anchors["last_frost"], -a), weeks(anchors["last_frost"], -b))
        tasks.append(Task(*sown_indoors, pid, "indoors", f"Start {lname(p)} seeds indoors"))

    out = window(anchors, pl.get("plant_out"))
    if out:
        if "transplant" in methods or "sets" in methods:
            tasks.append(Task(out[0] - timedelta(days=10), out[0] - timedelta(days=1), pid, "harden",
                              f"Harden off {lname(p)} seedlings"))
        tasks.append(Task(*out, pid, "plant", _plant_title(p, methods)))

    sow = window(anchors, pl.get("direct_sow"))
    if sow:
        note = ""
        if pl.get("succession_days"):
            note = f"Sow a little more every {pl['succession_days']} days for a steady harvest."
        option = bool(out) and "transplant" in methods
        title = f"Or sow {lname(p)} seeds in the bed" if option else f"Sow {lname(p)} seeds in the bed"
        tasks.append(Task(*sow, pid, "sow", title, note, option))

    fall = pl.get("fall")
    fall_window = None
    if fall:
        fall_window = window(anchors, fall)
        method = fall.get("method")
        if method == "cloves":
            title = f"Plant {lname(p)} cloves"
        elif method == "direct_sow":
            title = f"Sow {lname(p)} for a fall harvest"
        else:
            title = f"Plant {lname(p)} for a fall harvest"
        tasks.append(Task(*fall_window, pid, "fall", title, fall.get("note", "")))

    # When the first harvest should start, counted the way the plant's data counts days.
    starts: list[tuple[date, date]] = []
    counted_from = p["days_to_harvest"]["from"]
    if counted_from == "transplant" and out:
        starts.append(out)
    elif counted_from == "sowing":
        if sow:
            starts.append(sow)
        elif sown_indoors:
            starts.append(sown_indoors)
    elif counted_from == "planting" and out:
        starts.append(out)
    if fall_window and (counted_from == "planting" or not starts):
        starts.append(fall_window)
    for begin, end in starts:
        h0, h1 = begin + timedelta(days=days[0]), end + timedelta(days=days[1])
        weeks_long = p.get("harvest_weeks")
        if p["kind"] == "flower":
            note = f"Blooms for about {weeks_long} weeks." if weeks_long and weeks_long > 1 else ""
            tasks.append(Task(h0, h1, pid, "bloom", f"{P.plain_name(p)} starts blooming", note))
            continue
        note = f"Picking usually goes on for about {weeks_long} weeks." if weeks_long and weeks_long > 1 else ""
        if p["kind"] == "fruit" and p["life_cycle"] == "perennial":
            note = ("Day-neutral and everbearing types can fruit the first summer; June-bearing types "
                    "fruit the year after planting. " + note).strip()
        tasks.append(Task(h0, h1, pid, "harvest", f"First {lname(p)} harvest", note))
        if tender and h0 > first_frost:
            warnings.append(
                f"{name} may not finish before your average first fall frost ({first_frost:%B %-d}). Pick a "
                "fast variety, or start it indoors so it gets a head start."
            )
    return tasks, warnings


def calendar(plant_ids: list[str], anchors: dict[str, date], catalog: dict | None = None) -> tuple[list[Task], list[str]]:
    catalog = catalog or P.catalog()
    tasks: list[Task] = []
    warnings: list[str] = []
    for pid in plant_ids:
        p = catalog.get(pid)
        if p is None:
            continue
        t, w = tasks_for(pid, p, anchors)
        tasks.extend(t)
        warnings.extend(w)
    order = list(KIND_LABELS)
    tasks.sort(key=lambda t: (t.start, order.index(t.kind), t.plant_id))
    return tasks, warnings


GROUP_TITLES = {
    "indoors": "Start seeds indoors",
    "harden": "Harden off seedlings",
    "plant": "Plant in the bed",
    "sow": "Sow seeds in the bed",
    "fall": "Fall planting",
    "harvest": "First harvest",
    "bloom": "Starts blooming",
}


def group_title(kind: str, tasks: list[Task], catalog: dict) -> str:
    """One line for tasks that share dates: 'Start seeds indoors: kale and tomato'."""
    if len(tasks) == 1:
        return tasks[0].title
    names = [lname(catalog[t.plant_id], plural=False) for t in tasks]
    if kind == "plant":
        names = [t.title.removeprefix("Plant ") for t in tasks]
    if kind == "fall":
        return "; ".join(t.title for t in tasks)
    listed = ", ".join(names[:-1]) + f" and {names[-1]}"
    title = GROUP_TITLES[kind]
    if all(t.option for t in tasks):
        title = "Or " + title[0].lower() + title[1:]
    return f"{title}: {listed}"


def date_range(start: date, end: date) -> str:
    if start == end:
        return f"{start:%b %-d}"
    if start.year != end.year:
        return f"{start:%b %-d, %Y} to {end:%b %-d, %Y}"
    if start.month == end.month:
        return f"{start:%b %-d} to {end:%-d}"
    return f"{start:%b %-d} to {end:%b %-d}"
