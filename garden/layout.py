"""Suggest where plants go in your beds, and explain how neighbors get along.

A bed is a grid of 1 ft squares with north at the top (row 0). The suggestion:
- puts tall and trellised plants on the north side, so they don't shade the rest;
- keeps each plant's squares together;
- puts good neighbors side by side, and keeps "keep apart" pairs from touching;
- spreads plant families out, so a pest doesn't find a whole row of its favorite food;
- gives sprawling plants an edge to spill over, and tucks helper flowers in among the crops.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from . import plants as P
from .store import Bed, Layout

AROUND = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
# How much a pair's evidence counts when choosing spots. Unproven chart claims don't move plants.
WEIGHT = {"research": 3.0, "practical": 3.0, "mixed": 1.0, "tradition": 0.0}
HEIGHT_ORDER = {"tall": 0, "medium": 1, "short": 2}
PERENNIAL = ("perennial", "tender_perennial")


@dataclass
class Note:
    kind: str  # good, avoid, watch, lore, shade, space, family, depth, sun, zone, perennial
    text: str
    evidence: str | None = None
    plants: tuple[str, ...] = ()
    sources: list = field(default_factory=list)

    @property
    def is_problem(self) -> bool:
        return self.kind in ("avoid", "shade", "space", "depth", "sun", "zone")


@dataclass
class Suggestion:
    layouts: dict[int, Layout]
    unplaced: dict[str, int]  # plant id -> squares that didn't fit
    reasons: dict[str, str]  # plant id -> why not


def note_kind(pr: dict) -> str:
    """good, avoid or watch; a pair that's only garden tradition is 'lore', never a problem."""
    if pr.get("evidence") == "tradition":
        return "lore"
    return pr.get("relation", "good")


def lname(p: dict, plural: bool = False) -> str:
    """A plant's name inside a sentence: 'tomatoes', 'pepper', but 'Swiss chard'."""
    name = p["plural"] if plural else P.plain_name(p)
    return name if name.split()[0] in ("Swiss", "French") else name[0].lower() + name[1:]


def sun_ok(p: dict, bed: Bed) -> bool:
    need = p["sun"]["min_hours"] - (2 if p["sun"].get("part_shade_ok") else 0)
    return bed.sun_hours >= need


def depth_ok(p: dict, bed: Bed) -> bool:
    return bed.depth_in >= p["depth_in"]["min"]


def big_sprawler(p: dict) -> bool:
    """A plant that spills over its neighbors: sprawling and more than one square or not short."""
    return bool(p["size"].get("sprawls")) and (P.footprint(p) != (1, 1) or P.height_class(p) != "short")


def gone_before(p: dict, q: dict) -> bool:
    """True when p is a quick spring crop, picked before frost-tender q is even planted."""
    return p["season"] == "cool" and p["days_to_harvest"]["days"][1] <= 40 and q["frost"] == "tender"


def needs_full_sun(p: dict) -> bool:
    return p["sun"]["min_hours"] >= 6 and not p["sun"].get("part_shade_ok")


def block(x: int, y: int, w: int, h: int) -> list[tuple[int, int]]:
    return [(x + i, y + j) for j in range(h) for i in range(w)]


def touching(bed: Bed, squares: list[tuple[int, int]]) -> set[tuple[int, int]]:
    """Squares that touch these (sides and corners), inside the bed."""
    inside = set(squares)
    out = set()
    for x, y in squares:
        for dx, dy in AROUND:
            n = (x + dx, y + dy)
            if n not in inside and 0 <= n[0] < bed.cols and 0 <= n[1] < bed.rows:
                out.add(n)
    return out


def side_by_side(n: tuple[int, int], squares: list[tuple[int, int]]) -> bool:
    return any(abs(n[0] - x) + abs(n[1] - y) == 1 for x, y in squares)


def squares_of(layout: Layout, square: tuple[int, int]) -> list[tuple[int, int]]:
    """All squares of the plant at this square (several for big plants)."""
    cell = layout.get(square)
    if not cell:
        return []
    if cell[1]:
        return sorted(s for s, c in layout.items() if c[1] == cell[1])
    return [square]


def remove_at(layout: Layout, square: tuple[int, int]) -> Layout:
    new = dict(layout)
    for s in squares_of(layout, square):
        new.pop(s, None)
    return new


def place(bed: Bed, layout: Layout, x: int, y: int, pid: str, catalog: dict | None = None) -> tuple[Layout, str | None]:
    """Put a plant at (x, y), replacing what's there. Big plants shift to fit inside the bed.

    Returns the new layout, and a message if it couldn't be placed.
    """
    catalog = catalog or P.catalog()
    p = catalog[pid]
    w, h = P.footprint(p)
    if w > bed.cols or h > bed.rows:
        return layout, f"One {lname(p)} plant needs {w} by {h} ft, and this bed is too small for it."
    x0, y0 = min(x, bed.cols - w), min(y, bed.rows - h)
    new = dict(layout)
    for s in block(x0, y0, w, h):
        new = remove_at(new, s)
    gid = f"{pid}-{uuid.uuid4().hex[:8]}" if w * h > 1 else None
    for s in block(x0, y0, w, h):
        new[s] = (pid, gid)
    return new, None


def _score(p: dict, pid: str, bed: Bed, grid: Layout, squares: list[tuple[int, int]], catalog: dict) -> float:
    s = 0.0
    hc = P.height_class(p)
    xs = [x for x, _ in squares]
    ys = [y for _, y in squares]
    top, bottom = min(ys), max(ys)
    north = 1.0 if bed.rows == 1 else 1.0 - ((top + bottom) / 2) / (bed.rows - 1)  # 1 = north edge
    if hc == "tall":
        s += 6 * north + (2 if top == 0 else 0)
    elif hc == "short":
        s += 3 * (1 - north)
    else:
        s += 2 * (1 - abs(north - 0.5) * 2)
    on_edge = min(xs) == 0 or max(xs) == bed.cols - 1 or top == 0 or bottom == bed.rows - 1
    if p["size"].get("sprawls") and on_edge:
        s += 3
    crops_nearby = set()
    for n in touching(bed, squares):
        cell = grid.get(n)
        q = catalog.get(cell[0]) if cell else None
        if q is None:
            continue
        qid = cell[0]
        if qid == pid:
            s += 2.0 if side_by_side(n, squares) else 1.0
            continue
        crops_nearby.add(qid)
        pr = P.pair(pid, qid)
        if pr:
            w = WEIGHT.get(pr.get("evidence"), 0.0)
            relation = pr.get("relation")
            if relation == "good":
                s += w
            elif relation == "avoid":
                s -= 2 * w
            else:  # watch: they share pests, so spread them out a little
                s -= 1.0
        elif q["family_key"] == p["family_key"]:
            s -= 1.0
        qh = P.height_class(q)
        if n[1] > bottom and qh == "tall" and hc != "tall" and needs_full_sun(p):
            s -= 3  # a tall plant on its south side would shade it
        if n[1] < top and hc == "tall" and qh != "tall" and needs_full_sun(q):
            s -= 3  # it would shade a sun lover on its north side
        if big_sprawler(q) and hc == "short" and not gone_before(p, q):
            s -= 3
        if big_sprawler(p) and qh == "short" and not gone_before(q, p):
            s -= 3
    if p["kind"] == "flower":
        s += 0.8 * sum(1 for c in crops_nearby if catalog[c]["kind"] != "flower")
    return s


def bed_fit(p: dict, bed: Bed) -> float:
    """How well a bed suits a plant: enough sun counts most, then extra depth."""
    score = 0.0
    need = p["sun"]["min_hours"]
    if bed.sun_hours >= need:
        score += 3
    elif p["sun"].get("part_shade_ok") and bed.sun_hours >= need - 2:
        score += 1
    if bed.depth_in >= p["depth_in"]["best"]:
        score += 1
    return score


def suggest(beds: list[Bed], wishes: dict[str, int], catalog: dict | None = None) -> Suggestion:
    """Place every wished-for plant in the beds, best spot first. Existing plans are ignored.

    Plants go in this order: big ones first, then tall, medium and short; sun lovers before
    plants that take shade; helper flowers last, so they fill in among the crops. Each plant's
    squares stay together.
    """
    catalog = catalog or P.catalog()
    grids: dict[int, Layout] = {b.id: {} for b in beds}
    unplaced: dict[str, int] = {}
    reasons: dict[str, str] = {}
    if not beds:
        return Suggestion(grids, dict(wishes), {pid: "there are no beds yet" for pid in wishes})

    order = list(wishes)
    todo = [pid for pid, n in wishes.items() if n > 0 and pid in catalog]

    def sort_key(pid: str):
        p = catalog[pid]
        w, h = P.footprint(p)
        return (-(w * h), HEIGHT_ORDER[P.height_class(p)], bool(p["sun"].get("part_shade_ok")),
                p["kind"] == "flower", order.index(pid))

    groups = 0
    for pid in sorted(todo, key=sort_key):
        p = catalog[pid]
        w, h = P.footprint(p)
        units = max(1, round(wishes[pid] / (w * h))) if w * h > 1 else wishes[pid]
        deep = [b for b in beds if depth_ok(p, b)]
        if not deep:
            unplaced[pid] = units * w * h
            reasons[pid] = (
                f"it needs at least {p['depth_in']['min']} in of soil, and your deepest bed is "
                f"{max(b.depth_in for b in beds)} in"
            )
            continue
        options = [b for b in deep if sun_ok(p, b)] or deep
        mine: dict[int, list[tuple[int, int]]] = {}
        for _ in range(units):
            best = None
            for b in options:
                grid = grids[b.id]
                here = mine.get(b.id, [])
                for y in range(b.rows - h + 1):
                    for x in range(b.cols - w + 1):
                        squares = block(x, y, w, h)
                        if any(s in grid for s in squares):
                            continue
                        score = _score(p, pid, b, grid, squares, catalog) + bed_fit(p, b)
                        if here:
                            score += 6 if any(side_by_side(s, here) for s in squares) else 2
                        elif mine:
                            score -= 4  # already started in another bed
                        score -= 0.001 * (y * b.cols + x)  # ties go to the north-west corner
                        if best is None or score > best[0]:
                            best = (score, b, squares)
            if best is None:
                unplaced[pid] = unplaced.get(pid, 0) + w * h
                reasons.setdefault(pid, "there weren't enough free squares left")
                continue
            _, b, squares = best
            gid = None
            if w * h > 1:
                groups += 1
                gid = f"{pid}-{groups}"
            for s in squares:
                grids[b.id][s] = (pid, gid)
            mine.setdefault(b.id, []).extend(squares)
    return Suggestion(grids, unplaced, reasons)


def square_notes(bed: Bed, layout: Layout, x: int, y: int, catalog: dict | None = None) -> list[Note]:
    """How the plant at (x, y) gets along with the plants around it."""
    catalog = catalog or P.catalog()
    cell = layout.get((x, y))
    p = catalog.get(cell[0]) if cell else None
    if p is None:
        return []
    pid = cell[0]
    squares = squares_of(layout, (x, y))
    top = min(y_ for _, y_ in squares)
    bottom = max(y_ for _, y_ in squares)
    notes: list[Note] = []
    seen: set[tuple[str, str]] = set()

    def add(key: tuple[str, str], note: Note) -> None:
        if key not in seen:
            seen.add(key)
            notes.append(note)

    for n in sorted(touching(bed, squares)):
        c = layout.get(n)
        q = catalog.get(c[0]) if c else None
        if q is None or c[0] == pid:
            continue
        qid = c[0]
        pr = P.pair(pid, qid)
        if pr:
            add(("pair", qid), Note(note_kind(pr), pr["reason"], pr.get("evidence"), (pid, qid), pr.get("sources", [])))
        elif q["family_key"] == p["family_key"]:
            add(
                ("family", qid),
                Note(
                    "family",
                    f"{p['plural']} and {lname(q, True)} are both in the {P.family_name(p['family_key']).lower()}, "
                    "so they can share pests and diseases. That's fine for a season. Next year, give this "
                    "family a different spot.",
                    None,
                    (pid, qid),
                ),
            )
        if big_sprawler(q) and P.height_class(p) == "short" and not pr and not gone_before(p, q):
            add(
                ("space", qid),
                Note("space", f"{q['plural']} spread out and can crowd the {lname(p, True)}. Keep them trimmed "
                     "back, or move them to an edge or corner of the bed.", None, (pid, qid)),
            )
        hp, hq = P.height_class(p), P.height_class(q)
        if n[1] > bottom and hq == "tall" and hp != "tall" and needs_full_sun(p):
            add(
                ("shade", qid),
                Note("shade", f"The {lname(q)} on its south side will shade it for part of the day, and "
                     f"{lname(p, True)} need at least {p['sun']['min_hours']} hours of sun.", None, (pid, qid)),
            )
        if n[1] < top and hp == "tall" and hq != "tall" and needs_full_sun(q):
            add(
                ("shade", qid),
                Note("shade", f"It will shade the {lname(q)} on its north side, which needs at least "
                     f"{q['sun']['min_hours']} hours of sun.", None, (pid, qid)),
            )
    rank = {"avoid": 0, "shade": 1, "space": 2, "watch": 3, "good": 4, "lore": 5, "family": 6}
    notes.sort(key=lambda nt: rank.get(nt.kind, 5))
    return notes


def bed_notes(bed: Bed, layout: Layout, zone: int | None = None, catalog: dict | None = None) -> list[Note]:
    """Everything worth knowing about one bed's plan: problems first."""
    catalog = catalog or P.catalog()
    here = []
    for pid, _ in layout.values():
        if pid not in here and pid in catalog:
            here.append(pid)
    notes: list[Note] = []
    for pid in here:
        p = catalog[pid]
        if not depth_ok(p, bed):
            notes.append(Note("depth", f"{p['plural']} need at least {p['depth_in']['min']} in of soil, and this bed "
                                       f"is {bed.depth_in} in deep.", None, (pid,)))
        if not sun_ok(p, bed):
            notes.append(Note("sun", f"{p['plural']} need about {p['sun']['min_hours']} hours of direct sun, and this "
                                     f"bed gets about {bed.sun_hours}.", None, (pid,)))
        if zone and p.get("hardy_zones") and p["life_cycle"] in PERENNIAL:
            lo, hi = p["hardy_zones"]
            if zone < lo - 1:
                notes.append(Note("zone", f"{p['name']} won't live through the winter outdoors in zone {zone} (it's "
                                          f"hardy in zones {lo} to {hi}). Grow it for one season, or move it indoors "
                                          "in fall.", None, (pid,)))
            elif zone == lo - 1:
                notes.append(Note("zone", f"Zone {zone} is colder than {lname(p)} usually takes (zones {lo} to {hi}). "
                                          "Choose a very cold-hardy variety and cover it with thick mulch for winter, "
                                          "or grow it for one season.", None, (pid,)))
            elif zone == lo:
                notes.append(Note("zone", f"Zone {zone} is as cold as {lname(p)} can take, and soil in a raised bed "
                                          "gets colder than the ground in winter. Mulch it well in late fall.", None, (pid,)))
            elif zone > hi:
                notes.append(Note("zone", f"Zone {zone} is warmer than {lname(p)} likes (zones {lo} to {hi}). Give it "
                                          "afternoon shade, or grow it as a cool season plant.", None, (pid,)))
            else:
                notes.append(Note("perennial", f"{p['name']} comes back each year. Give it an end or edge of the bed "
                                               "where it won't be dug up.", None, (pid,)))
    seen: set = set()
    done: set = set()
    for (x, y), (pid, gid) in sorted(layout.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        key = gid or (x, y)
        if key in done:
            continue
        done.add(key)
        for nt in square_notes(bed, layout, x, y, catalog):
            k = (nt.kind, frozenset(nt.plants), nt.text if nt.kind == "shade" else "")
            if k not in seen:
                seen.add(k)
                notes.append(nt)
    rank = {"depth": 0, "sun": 0, "zone": 0, "avoid": 1, "shade": 2, "space": 3, "watch": 4, "good": 5,
            "lore": 6, "perennial": 7, "family": 8}
    notes.sort(key=lambda nt: rank.get(nt.kind, 7))
    return notes


def counts(layout: Layout, catalog: dict | None = None) -> dict[str, int]:
    """Squares used by each plant."""
    out: dict[str, int] = {}
    for pid, _ in layout.values():
        out[pid] = out.get(pid, 0) + 1
    return out
