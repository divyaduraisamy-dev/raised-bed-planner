"""Saves your garden on this computer, in data/garden.db (not in git).

Set the GARDEN_DB environment variable to use another file (the tests do).
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS beds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    length_ft INTEGER NOT NULL,
    width_ft INTEGER NOT NULL,
    depth_in INTEGER NOT NULL,
    sun_hours INTEGER NOT NULL,
    north TEXT NOT NULL,
    position INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS wishlist (plant_id TEXT PRIMARY KEY, squares INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS squares (
    bed_id INTEGER NOT NULL,
    year INTEGER NOT NULL,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    plant_id TEXT NOT NULL,
    group_id TEXT,
    PRIMARY KEY (bed_id, year, x, y)
);
"""

# Sun choices: label -> hours of direct sun we plan with.
SUN_CHOICES = {
    "Full sun: 8 hours or more": 8,
    "Mostly sun: 6 to 8 hours": 6,
    "Part sun: 4 to 6 hours": 4,
    "Shade: under 4 hours": 2,
}
NORTH_CHOICES = {
    "A long side": "long",
    "A short side": "short",
    "Not sure": "unsure",
}

Layout = dict[tuple[int, int], tuple[str, str | None]]  # (x, y) -> (plant id, group id)


def db_path() -> Path:
    return Path(os.environ.get("GARDEN_DB", ROOT / "data" / "garden.db"))


@contextmanager
def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    try:
        con.executescript(SCHEMA)
        yield con
        con.commit()
    finally:
        con.close()


@dataclass(frozen=True)
class Bed:
    id: int
    name: str
    length_ft: int
    width_ft: int
    depth_in: int
    sun_hours: int
    north: str  # "long", "short" or "unsure" (drawn as "long")
    position: int = 0

    @property
    def cols(self) -> int:
        """Squares along the north edge (left to right on the map)."""
        long_side, short_side = max(self.length_ft, self.width_ft), min(self.length_ft, self.width_ft)
        return short_side if self.north == "short" else long_side

    @property
    def rows(self) -> int:
        """Squares from north (top) to south (bottom)."""
        long_side, short_side = max(self.length_ft, self.width_ft), min(self.length_ft, self.width_ft)
        return long_side if self.north == "short" else short_side

    @property
    def squares(self) -> int:
        return self.cols * self.rows

    @property
    def sun_label(self) -> str:
        for label, hours in SUN_CHOICES.items():
            if hours == self.sun_hours:
                return label.split(":")[0].lower()
        return f"{self.sun_hours} hours of sun"


# Settings ---------------------------------------------------------------------------------


def get_setting(key: str, default=None):
    with connect() as con:
        row = con.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def set_setting(key: str, value) -> None:
    with connect() as con:
        con.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )


# Beds -------------------------------------------------------------------------------------


def list_beds() -> list[Bed]:
    with connect() as con:
        rows = con.execute(
            "SELECT id, name, length_ft, width_ft, depth_in, sun_hours, north, position FROM beds ORDER BY position, id"
        ).fetchall()
    return [Bed(*r) for r in rows]


def get_bed(bed_id: int) -> Bed | None:
    return next((b for b in list_beds() if b.id == bed_id), None)


def add_bed(name: str, length_ft: int, width_ft: int, depth_in: int, sun_hours: int, north: str) -> int:
    with connect() as con:
        pos = con.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM beds").fetchone()[0]
        cur = con.execute(
            "INSERT INTO beds (name, length_ft, width_ft, depth_in, sun_hours, north, position) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, length_ft, width_ft, depth_in, sun_hours, north, pos),
        )
        return int(cur.lastrowid)


def update_bed(bed_id: int, name: str, length_ft: int, width_ft: int, depth_in: int, sun_hours: int, north: str) -> None:
    """Change a bed. If its shape changed, plants that no longer fit are removed."""
    old = get_bed(bed_id)
    with connect() as con:
        con.execute(
            "UPDATE beds SET name = ?, length_ft = ?, width_ft = ?, depth_in = ?, sun_hours = ?, north = ? WHERE id = ?",
            (name, length_ft, width_ft, depth_in, sun_hours, north, bed_id),
        )
    new = get_bed(bed_id)
    if old and new and (old.cols, old.rows) != (new.cols, new.rows):
        with connect() as con:
            rows = con.execute("SELECT year, x, y, group_id FROM squares WHERE bed_id = ?", (bed_id,)).fetchall()
            # A plant that covers several squares goes whole if any part of it no longer fits.
            cut = {(yr, g) for yr, x, y, g in rows if g and (x >= new.cols or y >= new.rows)}
            con.execute("DELETE FROM squares WHERE bed_id = ? AND (x >= ? OR y >= ?)", (bed_id, new.cols, new.rows))
            for yr, g in cut:
                con.execute("DELETE FROM squares WHERE bed_id = ? AND year = ? AND group_id = ?", (bed_id, yr, g))


def delete_bed(bed_id: int) -> None:
    with connect() as con:
        con.execute("DELETE FROM squares WHERE bed_id = ?", (bed_id,))
        con.execute("DELETE FROM beds WHERE id = ?", (bed_id,))


# What to grow -----------------------------------------------------------------------------


def get_wishlist() -> dict[str, int]:
    with connect() as con:
        return {pid: n for pid, n in con.execute("SELECT plant_id, squares FROM wishlist ORDER BY rowid")}


def set_wish(plant_id: str, squares: int) -> None:
    with connect() as con:
        if squares <= 0:
            con.execute("DELETE FROM wishlist WHERE plant_id = ?", (plant_id,))
        else:
            con.execute(
                "INSERT INTO wishlist (plant_id, squares) VALUES (?, ?) ON CONFLICT(plant_id) DO UPDATE SET squares = excluded.squares",
                (plant_id, squares),
            )


# Layout -----------------------------------------------------------------------------------


def get_layout(bed_id: int, year: int) -> Layout:
    with connect() as con:
        rows = con.execute("SELECT x, y, plant_id, group_id FROM squares WHERE bed_id = ? AND year = ?", (bed_id, year))
        return {(x, y): (pid, gid) for x, y, pid, gid in rows}


def set_layout(bed_id: int, year: int, layout: Layout) -> None:
    with connect() as con:
        con.execute("DELETE FROM squares WHERE bed_id = ? AND year = ?", (bed_id, year))
        con.executemany(
            "INSERT INTO squares (bed_id, year, x, y, plant_id, group_id) VALUES (?, ?, ?, ?, ?, ?)",
            [(bed_id, year, x, y, pid, gid) for (x, y), (pid, gid) in layout.items()],
        )


def years_with_layouts() -> list[int]:
    with connect() as con:
        return [y for (y,) in con.execute("SELECT DISTINCT year FROM squares ORDER BY year")]
