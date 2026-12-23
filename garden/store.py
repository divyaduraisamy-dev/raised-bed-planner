"""Saves gardens.

On your computer the garden is saved in data/garden.db (not in git); set the GARDEN_DB environment
variable to use another file (the tests do). Online, gardens are saved in the online database
(Postgres at Neon), each under its owner's code from garden.account. Every query is limited to the
current owner, so no one sees anyone else's garden.
"""

from __future__ import annotations

import json
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import Column, Engine, Integer, MetaData, String, Table, Text, create_engine, text

from garden import account, mode

ROOT = Path(__file__).resolve().parent.parent

META = MetaData()


def _key(name: str, kind=String) -> Column:
    return Column(name, kind, primary_key=True, autoincrement=False)


Table("settings", META, _key("owner"), _key("key"), Column("value", Text, nullable=False))
Table(
    "beds", META,
    Column("id", Integer, primary_key=True),
    Column("owner", String, nullable=False, index=True),
    Column("name", String, nullable=False),
    Column("length_ft", Integer, nullable=False),
    Column("width_ft", Integer, nullable=False),
    Column("depth_in", Integer, nullable=False),
    Column("sun_hours", Integer, nullable=False),
    Column("north", String, nullable=False),
    Column("position", Integer, nullable=False, server_default="0"),
    sqlite_autoincrement=True,  # a removed bed's number is never given to a new bed
)
Table(
    "wishlist", META, _key("owner"), _key("plant_id"),
    Column("squares", Integer, nullable=False),
    Column("seq", Integer, nullable=False),  # the order plants were added
)
Table(
    "squares", META, _key("owner"), _key("bed_id", Integer), _key("year", Integer), _key("x", Integer),
    _key("y", Integer),
    Column("plant_id", String, nullable=False),
    Column("group_id", String),
)
Table(
    "plantings", META, _key("owner"), _key("bed_id", Integer), _key("year", Integer), _key("x", Integer),
    _key("y", Integer),
    Column("plant_id", String, nullable=False),
    Column("planted_on", String, nullable=False),
    Column("method", String, nullable=False),
)
Table(
    "log", META,
    Column("id", Integer, primary_key=True),
    Column("owner", String, nullable=False, index=True),
    Column("day", String, nullable=False),
    Column("kind", String, nullable=False),
    Column("task", Text, nullable=False),
    Column("bed_id", Integer),
    Column("plant_id", String),
    Column("note", Text),
    sqlite_autoincrement=True,
)
Table("cache", META, _key("owner"), _key("key"), Column("saved_at", String, nullable=False),
      Column("value", Text, nullable=False))

TABLES = ("settings", "beds", "wishlist", "squares", "plantings", "log", "cache")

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


def _url() -> str:
    if not mode.is_online():
        return f"sqlite:///{db_path()}"
    url = account.database_url()
    if not url:
        raise RuntimeError("The online database isn't set up: add [database] url to the app's secrets.")
    # Neon gives postgresql://...; SQLAlchemy needs to be told to use psycopg (version 3).
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


_engines: dict[str, Engine] = {}
_engines_lock = threading.Lock()


def engine() -> Engine:
    url = _url()
    with _engines_lock:
        eng = _engines.get(url)
        if eng is None:
            if url.startswith("sqlite"):
                Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
                eng = create_engine(url)
            else:
                # Neon closes idle connections when it sleeps: test each one before use and renew them
                # every few minutes. prepare_threshold=None keeps psycopg working through Neon's pooler.
                eng = create_engine(url, pool_pre_ping=True, pool_recycle=240, pool_size=3, max_overflow=5,
                                    connect_args={"prepare_threshold": None})
            META.create_all(eng)
            _engines[url] = eng
    return eng


@contextmanager
def connect():
    """One transaction, plus the current owner's code: `with connect() as (con, me):`."""
    me = account.owner()
    with engine().begin() as con:
        yield con, me


def q(sql: str):
    return text(sql)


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
    with connect() as (con, me):
        row = con.execute(q("SELECT value FROM settings WHERE owner = :me AND key = :key"),
                          {"me": me, "key": key}).fetchone()
    return json.loads(row[0]) if row else default


def set_setting(key: str, value) -> None:
    with connect() as (con, me):
        con.execute(
            q("INSERT INTO settings (owner, key, value) VALUES (:me, :key, :value) "
              "ON CONFLICT (owner, key) DO UPDATE SET value = excluded.value"),
            {"me": me, "key": key, "value": json.dumps(value)},
        )


# Beds -------------------------------------------------------------------------------------

BED_COLUMNS = "id, name, length_ft, width_ft, depth_in, sun_hours, north, position"


def list_beds() -> list[Bed]:
    with connect() as (con, me):
        rows = con.execute(q(f"SELECT {BED_COLUMNS} FROM beds WHERE owner = :me ORDER BY position, id"),
                           {"me": me}).fetchall()
    return [Bed(*r) for r in rows]


def get_bed(bed_id: int) -> Bed | None:
    return next((b for b in list_beds() if b.id == bed_id), None)


def add_bed(name: str, length_ft: int, width_ft: int, depth_in: int, sun_hours: int, north: str) -> int:
    with connect() as (con, me):
        pos = con.execute(q("SELECT COALESCE(MAX(position), 0) + 1 FROM beds WHERE owner = :me"), {"me": me}).scalar()
        new_id = con.execute(
            q("INSERT INTO beds (owner, name, length_ft, width_ft, depth_in, sun_hours, north, position) "
              "VALUES (:me, :name, :length_ft, :width_ft, :depth_in, :sun_hours, :north, :pos) RETURNING id"),
            {"me": me, "name": name, "length_ft": length_ft, "width_ft": width_ft, "depth_in": depth_in,
             "sun_hours": sun_hours, "north": north, "pos": pos},
        ).scalar()
    return int(new_id)


def update_bed(bed_id: int, name: str, length_ft: int, width_ft: int, depth_in: int, sun_hours: int, north: str) -> None:
    """Change a bed. If its shape changed, plants that no longer fit are removed."""
    old = get_bed(bed_id)
    with connect() as (con, me):
        con.execute(
            q("UPDATE beds SET name = :name, length_ft = :length_ft, width_ft = :width_ft, depth_in = :depth_in, "
              "sun_hours = :sun_hours, north = :north WHERE owner = :me AND id = :id"),
            {"me": me, "id": bed_id, "name": name, "length_ft": length_ft, "width_ft": width_ft,
             "depth_in": depth_in, "sun_hours": sun_hours, "north": north},
        )
    new = get_bed(bed_id)
    if old and new and (old.cols, old.rows) != (new.cols, new.rows):
        with connect() as (con, me):
            args = {"me": me, "bed": bed_id, "cols": new.cols, "rows": new.rows}
            rows = con.execute(q("SELECT year, x, y, group_id FROM squares WHERE owner = :me AND bed_id = :bed"),
                               args).fetchall()
            # A plant that covers several squares goes whole if any part of it no longer fits.
            cut = {(yr, g) for yr, x, y, g in rows if g and (x >= new.cols or y >= new.rows)}
            con.execute(q("DELETE FROM squares WHERE owner = :me AND bed_id = :bed AND (x >= :cols OR y >= :rows)"),
                        args)
            for yr, g in cut:
                con.execute(q("DELETE FROM squares WHERE owner = :me AND bed_id = :bed AND year = :yr AND group_id = :g"),
                            {**args, "yr": yr, "g": g})


def delete_bed(bed_id: int) -> None:
    with connect() as (con, me):
        args = {"me": me, "bed": bed_id}
        con.execute(q("DELETE FROM squares WHERE owner = :me AND bed_id = :bed"), args)
        con.execute(q("DELETE FROM plantings WHERE owner = :me AND bed_id = :bed"), args)
        con.execute(q("DELETE FROM beds WHERE owner = :me AND id = :bed"), args)


# What to grow -----------------------------------------------------------------------------


def get_wishlist() -> dict[str, int]:
    with connect() as (con, me):
        rows = con.execute(q("SELECT plant_id, squares FROM wishlist WHERE owner = :me ORDER BY seq, plant_id"),
                           {"me": me}).fetchall()
    return {pid: n for pid, n in rows}


def set_wish(plant_id: str, squares: int) -> None:
    with connect() as (con, me):
        args = {"me": me, "pid": plant_id, "n": squares}
        if squares <= 0:
            con.execute(q("DELETE FROM wishlist WHERE owner = :me AND plant_id = :pid"), args)
        else:
            # The owner appears twice, under two names: Postgres refuses one parameter that it reads
            # as two different types (text and varchar).
            con.execute(
                q("INSERT INTO wishlist (owner, plant_id, squares, seq) VALUES (:me, :pid, :n, "
                  "(SELECT COALESCE(MAX(seq), 0) + 1 FROM wishlist WHERE owner = :me_again)) "
                  "ON CONFLICT (owner, plant_id) DO UPDATE SET squares = excluded.squares"),
                args | {"me_again": me},
            )


# Layout -----------------------------------------------------------------------------------


def get_layout(bed_id: int, year: int) -> Layout:
    with connect() as (con, me):
        rows = con.execute(
            q("SELECT x, y, plant_id, group_id FROM squares WHERE owner = :me AND bed_id = :bed AND year = :year"),
            {"me": me, "bed": bed_id, "year": year},
        ).fetchall()
    return {(x, y): (pid, gid) for x, y, pid, gid in rows}


def set_layout(bed_id: int, year: int, layout: Layout) -> None:
    with connect() as (con, me):
        con.execute(q("DELETE FROM squares WHERE owner = :me AND bed_id = :bed AND year = :year"),
                    {"me": me, "bed": bed_id, "year": year})
        if layout:
            con.execute(
                q("INSERT INTO squares (owner, bed_id, year, x, y, plant_id, group_id) "
                  "VALUES (:me, :bed, :year, :x, :y, :pid, :gid)"),
                [{"me": me, "bed": bed_id, "year": year, "x": x, "y": y, "pid": pid, "gid": gid}
                 for (x, y), (pid, gid) in layout.items()],
            )


def years_with_layouts() -> list[int]:
    with connect() as (con, me):
        rows = con.execute(q("SELECT DISTINCT year FROM squares WHERE owner = :me ORDER BY year"), {"me": me}).fetchall()
    return [y for (y,) in rows]


# What's actually in the ground ---------------------------------------------------------------
# A planting is kept per square, with the plant it was for. If the square's plan changes to another
# plant, the old planting no longer matches and is ignored.

Planting = tuple[date, str]  # (planted on, "seeds" or "plants")


def get_plantings(bed_id: int, year: int) -> dict[tuple[int, int], Planting]:
    layout = get_layout(bed_id, year)
    with connect() as (con, me):
        rows = con.execute(
            q("SELECT x, y, plant_id, planted_on, method FROM plantings "
              "WHERE owner = :me AND bed_id = :bed AND year = :year"),
            {"me": me, "bed": bed_id, "year": year},
        ).fetchall()
    out = {}
    for x, y, pid, on, method in rows:
        if layout.get((x, y), (None,))[0] == pid:
            out[(x, y)] = (date.fromisoformat(on), method)
    return out


def set_planted(bed_id: int, year: int, squares: list[tuple[int, int]], plant_id: str, on: date | None, method: str = "seeds") -> None:
    """Mark squares as planted on a day, or clear them with on=None."""
    with connect() as (con, me):
        for x, y in squares:
            args = {"me": me, "bed": bed_id, "year": year, "x": x, "y": y}
            con.execute(q("DELETE FROM plantings WHERE owner = :me AND bed_id = :bed AND year = :year "
                          "AND x = :x AND y = :y"), args)
            if on is not None:
                con.execute(
                    q("INSERT INTO plantings (owner, bed_id, year, x, y, plant_id, planted_on, method) "
                      "VALUES (:me, :bed, :year, :x, :y, :pid, :on, :method)"),
                    {**args, "pid": plant_id, "on": on.isoformat(), "method": method},
                )


def any_planted(year: int) -> bool:
    return any(get_plantings(b.id, year) for b in list_beds())


# The done log ------------------------------------------------------------------------------------


def add_log(day: date, kind: str, task: str, bed_id: int | None = None, plant_id: str | None = None, note: str = "") -> None:
    with connect() as (con, me):
        con.execute(
            q("INSERT INTO log (owner, day, kind, task, bed_id, plant_id, note) "
              "VALUES (:me, :day, :kind, :task, :bed, :pid, :note)"),
            {"me": me, "day": day.isoformat(), "kind": kind, "task": task, "bed": bed_id, "pid": plant_id,
             "note": note},
        )


def remove_log(day: date, task: str) -> None:
    with connect() as (con, me):
        con.execute(q("DELETE FROM log WHERE owner = :me AND day = :day AND task = :task"),
                    {"me": me, "day": day.isoformat(), "task": task})


def get_log(since: date | None = None) -> list[dict]:
    with connect() as (con, me):
        rows = con.execute(
            q("SELECT day, kind, task, bed_id, plant_id, note FROM log WHERE owner = :me AND day >= :since "
              "ORDER BY day, id"),
            {"me": me, "since": (since or date(1900, 1, 1)).isoformat()},
        ).fetchall()
    return [dict(day=date.fromisoformat(d), kind=k, task=t, bed_id=b, plant_id=p, note=n) for d, k, t, b, p, n in rows]


# A small cache (weather answers) ------------------------------------------------------------------


def cache_get(key: str, max_age_hours: float):
    with connect() as (con, me):
        row = con.execute(q("SELECT saved_at, value FROM cache WHERE owner = :me AND key = :key"),
                          {"me": me, "key": key}).fetchone()
    if not row:
        return None
    age = (datetime.now() - datetime.fromisoformat(row[0])).total_seconds() / 3600
    return json.loads(row[1]) if age <= max_age_hours else None


def cache_set(key: str, value) -> None:
    with connect() as (con, me):
        con.execute(
            q("INSERT INTO cache (owner, key, saved_at, value) VALUES (:me, :key, :at, :value) "
              "ON CONFLICT (owner, key) DO UPDATE SET saved_at = excluded.saved_at, value = excluded.value"),
            {"me": me, "key": key, "at": datetime.now().isoformat(timespec="seconds"), "value": json.dumps(value)},
        )


# Starting over --------------------------------------------------------------------------------------


def delete_everything() -> int:
    """Delete every saved row of the current owner's garden. Returns how many rows went."""
    gone = 0
    with connect() as (con, me):
        for table in TABLES:
            gone += con.execute(q(f"DELETE FROM {table} WHERE owner = :me"), {"me": me}).rowcount or 0
    return gone
