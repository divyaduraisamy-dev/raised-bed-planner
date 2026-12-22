"""The plant guide: data/plants/*.json and data/neighbors.json (format: docs/PLANT_SCHEMA.md).

Plants are plain dicts, read once and read again whenever a file changes.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import schema as S

ROOT = Path(__file__).resolve().parent.parent
PLANTS_DIR = ROOT / "data" / "plants"
NEIGHBORS_FILE = ROOT / "data" / "neighbors.json"
ORGANIC_FILE = ROOT / "data" / "organic.json"

_cache: dict[str, tuple] = {}


def _signature(paths: list[Path]) -> tuple:
    return tuple((p.name, p.stat().st_mtime_ns) for p in paths if p.exists())


def catalog() -> dict[str, dict]:
    """Every plant, in the starter list's order (then any extras, by name)."""
    paths = sorted(PLANTS_DIR.glob("*.json"))
    sig = _signature(paths)
    if _cache.get("plants", (None,))[0] != sig:
        plants = {}
        for path in paths:
            try:
                plants[path.stem] = json.loads(path.read_text())
            except json.JSONDecodeError:
                continue
        order = {pid: i for i, pid in enumerate(S.PLANT_IDS)}
        ordered = dict(sorted(plants.items(), key=lambda kv: (order.get(kv[0], 999), kv[1].get("name", ""))))
        _cache["plants"] = (sig, ordered)
    return _cache["plants"][1]


def get(pid: str) -> dict | None:
    return catalog().get(pid)


def pairs() -> dict[frozenset, dict]:
    """Neighbor pairs keyed by the two plant ids."""
    sig = _signature([NEIGHBORS_FILE])
    if _cache.get("pairs", (None,))[0] != sig:
        found: dict[frozenset, dict] = {}
        if NEIGHBORS_FILE.exists():
            try:
                for pr in json.loads(NEIGHBORS_FILE.read_text()).get("pairs", []):
                    if pr.get("a") and pr.get("b") and pr["a"] != pr["b"]:
                        found[frozenset((pr["a"], pr["b"]))] = pr
            except json.JSONDecodeError:
                pass
        _cache["pairs"] = (sig, found)
    return _cache["pairs"][1]


def organic() -> dict:
    """The organic options table (data/organic.json): safety lines and the six options."""
    sig = _signature([ORGANIC_FILE])
    if _cache.get("organic", (None,))[0] != sig:
        data: dict = {}
        if ORGANIC_FILE.exists():
            try:
                data = json.loads(ORGANIC_FILE.read_text())
            except json.JSONDecodeError:
                data = {}
        _cache["organic"] = (sig, data)
    return _cache["organic"][1]


def pair(a: str, b: str) -> dict | None:
    return pairs().get(frozenset((a, b)))


def pairs_for(pid: str) -> list[tuple[str, dict]]:
    """(other plant id, pair) for every pair that includes this plant."""
    out = []
    for key, pr in pairs().items():
        if pid in key:
            other = next(iter(key - {pid}))
            out.append((other, pr))
    return out


# Plain-word helpers -----------------------------------------------------------------------


def height_class(p: dict) -> str:
    """tall (goes on the north side), medium or short, from the plant's mature height."""
    high = p["size"]["height_in"][1]
    if high >= 40:
        return "tall"
    if high >= 20:
        return "medium"
    return "short"


def plain_name(p: dict) -> str:
    """'Pepper (sweet and hot)' -> 'Pepper'."""
    return re.sub(r"\s*\(.*?\)", "", p["name"]).strip()


def footprint(p: dict) -> tuple[int, int]:
    fp = p["spacing"].get("footprint") or [1, 1]
    return int(fp[0]), int(fp[1])


def plants_in(p: dict, squares: int) -> str:
    """How many plants fit in this many squares, in words."""
    w, h = footprint(p)
    if w * h > 1:
        n = max(1, squares // (w * h))
        return f"{n} plant{'s' if n != 1 else ''}"
    n = p["spacing"]["per_square"] * squares
    return f"{n} plant{'s' if n != 1 else ''}"


def spacing_text(p: dict) -> str:
    w, h = footprint(p)
    inches = p["spacing"]["inches_apart"]
    if w * h > 1:
        return f"One plant fills {w} by {h} squares ({w} by {h} ft), about {inches} in from its neighbors."
    n = p["spacing"]["per_square"]
    if n == 1:
        return f"1 plant per square, about {inches} in apart."
    return f"{n} plants per square, about {inches} in apart."


def family_label(key: str) -> str:
    name, other = S.FAMILIES.get(key, (key.title(), ""))
    return f"{name} ({other})" if other else name


def family_name(key: str) -> str:
    return S.FAMILIES.get(key, (key.title(), ""))[0]


def evidence_label(evidence: str | None) -> str:
    return S.EVIDENCE.get(evidence or "", "")


def sun_text(p: dict) -> str:
    hours = p["sun"]["min_hours"]
    text = f"At least {hours} hours of direct sun"
    if p["sun"].get("part_shade_ok"):
        text += "; takes some shade"
    return text


LEVEL_WORDS = {"easy": "Easy", "moderate": "Some care", "challenging": "Challenging"}
SEASON_WORDS = {"cool": "Cool season", "warm": "Warm season"}
FROST_WORDS = {
    "hardy": "Takes a hard frost",
    "half_hardy": "Takes a light frost",
    "tender": "Killed by frost",
}
KIND_WORDS = {"vegetable": "Vegetable", "herb": "Herb", "fruit": "Fruit", "flower": "Helper flower"}
