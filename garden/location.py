"""Hardiness zone and frost dates for a US ZIP code.

Reads the tables in data/location/ (built by tools/build_location_data.py). Nothing is looked up
online: the ZIP code is never sent to a geocoding service.

- Zone: 2023 USDA Plant Hardiness Zone Map ZIP listing (PRISM Group, Oregon State University).
- Frost dates: the nearest NOAA weather station's 1991-2020 normals for 32 F nights.
"""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
LOC = ROOT / "data" / "location"
EARTH_RADIUS_MI = 3958.8
M_TO_FT = 3.28084


@dataclass(frozen=True)
class Frost:
    """Frost dates as "MM/DD" strings (None when frost almost never comes, or can come any month).

    status: "dated" (normal), "no_freeze" (frost almost never), "too_cold" (frost possible any
    month), or "manual" (the gardener typed the dates).
    """

    status: str
    last: str | None = None          # average last spring frost (half of years freeze later)
    safe: str | None = None          # 9 years in 10 the last spring frost is earlier than this
    early_last: str | None = None    # 9 years in 10 a frost still comes after this
    first: str | None = None         # average first fall frost
    early_first: str | None = None   # 1 year in 10 the first fall frost has come by this date
    late_first: str | None = None
    season_days: int | None = None   # frost-free days in an average year
    station: str | None = None       # station name, for the credit line
    station_id: str | None = None
    distance_mi: float | None = None
    elevation_ft: int | None = None


@dataclass(frozen=True)
class Place:
    zip: str
    zone: str | None        # "6a"
    zone_temps: str | None  # "-10 to -5" (F): the average coldest winter night
    lat: float | None
    lon: float | None
    frost: Frost | None
    near_zip: str | None = None  # set when the location came from a nearby ZIP code

    @property
    def zone_number(self) -> int | None:
        return zone_number(self.zone)

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict | None) -> Place | None:
        if not d:
            return None
        frost = Frost(**d["frost"]) if d.get("frost") else None
        return Place(d["zip"], d.get("zone"), d.get("zone_temps"), d.get("lat"), d.get("lon"), frost, d.get("near_zip"))


def zone_number(code: str | None) -> int | None:
    if not code:
        return None
    digits = "".join(ch for ch in code if ch.isdigit())
    return int(digits) if digits else None


def data_ready() -> bool:
    return (LOC / "frost_stations.csv").exists() and (LOC / "zip_points.csv").exists() and any(
        (LOC / "prism").glob("phzm_*_zipcode_2023.csv")
    )


@lru_cache(maxsize=1)
def _zones() -> dict[str, tuple[str, str]]:
    zones: dict[str, tuple[str, str]] = {}
    for path in sorted((LOC / "prism").glob("phzm_*_zipcode_2023.csv")):
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                zones[row["zipcode"].strip().zfill(5)] = (row["zone"].strip(), row["trange"].strip())
    return zones


@lru_cache(maxsize=1)
def _points() -> dict[str, tuple[float, float]]:
    with open(LOC / "zip_points.csv", newline="") as f:
        return {r["zip"]: (float(r["lat"]), float(r["lon"])) for r in csv.DictReader(f)}


@lru_cache(maxsize=1)
def _stations() -> tuple[list[dict], np.ndarray, np.ndarray]:
    with open(LOC / "frost_stations.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    lat = np.radians(np.array([float(r["lat"]) for r in rows]))
    lon = np.radians(np.array([float(r["lon"]) for r in rows]))
    return rows, lat, lon


def nearest_station(lat: float, lon: float) -> tuple[dict, float]:
    """The closest weather station with frost data, and its distance in miles."""
    rows, slat, slon = _stations()
    la, lo = np.radians(lat), np.radians(lon)
    h = np.sin((slat - la) / 2) ** 2 + np.cos(la) * np.cos(slat) * np.sin((slon - lo) / 2) ** 2
    dist = 2 * EARTH_RADIUS_MI * np.arcsin(np.sqrt(h))
    i = int(np.argmin(dist))
    return rows[i], float(dist[i])


def _title(name: str) -> str:
    """'SYRACUSE HANCOCK INTL AP, NY US' -> 'Syracuse Hancock Intl Ap, NY'."""
    place, _, rest = name.partition(",")
    state = rest.strip().split(" ")[0] if rest.strip() else ""
    words = place.title()
    return f"{words}, {state}" if state else words


def frost_from_station(row: dict, distance_mi: float) -> Frost:
    elevation = row.get("elevation_m")
    common = dict(
        station=_title(row["name"]),
        station_id=row["station"],
        distance_mi=round(distance_mi, 1),
        elevation_ft=round(float(elevation) * M_TO_FT) if elevation not in (None, "") else None,
    )
    if row["status"] != "dated":
        return Frost(status=row["status"], **common)
    season = row.get("season_50")
    return Frost(
        status="dated",
        last=row["spring_50"],
        safe=row["spring_10"],
        early_last=row["spring_90"],
        first=row["fall_50"],
        early_first=row["fall_10"],
        late_first=row["fall_90"],
        season_days=round(float(season)) if season else None,
        **common,
    )


def lookup(zip_code: str) -> Place | None:
    """Zone and frost dates for a 5-digit ZIP code. None if the ZIP code isn't known at all."""
    z = (zip_code or "").strip()
    if len(z) != 5 or not z.isdigit():
        return None
    zone = _zones().get(z)
    point = _points().get(z)
    near = None
    if point is None and zone is not None:
        # PO box and business ZIP codes have no area of their own: use the closest ZIP code
        # number in the same 3-digit area, which is usually nearby.
        same_area = [k for k in _points() if k[:3] == z[:3]]
        if same_area:
            near = min(same_area, key=lambda k: abs(int(k) - int(z)))
            point = _points()[near]
    if zone is None and point is None:
        return None
    frost = None
    if point is not None:
        row, dist = nearest_station(*point)
        frost = frost_from_station(row, dist)
    return Place(
        zip=z,
        zone=zone[0] if zone else None,
        zone_temps=zone[1] if zone else None,
        lat=point[0] if point else None,
        lon=point[1] if point else None,
        frost=frost,
        near_zip=near,
    )


def month_day(md: str | None, year: int) -> date | None:
    """'05/13' -> date(year, 5, 13). Feb 29 becomes Feb 28 in other years."""
    if not md or "/" not in md:
        return None
    m, d = (int(x) for x in md.split("/"))
    try:
        return date(year, m, d)
    except ValueError:
        return date(year, m, 28)


def anchors(frost: Frost | None, year: int) -> dict[str, date] | None:
    """The planting anchors for a season (see docs/PLANT_SCHEMA.md): None without frost dates."""
    if frost is None or frost.status not in ("dated", "manual"):
        return None
    out = {
        "last_frost": month_day(frost.last, year),
        "safe_date": month_day(frost.safe, year),
        "first_frost": month_day(frost.first, year),
    }
    if None in out.values():
        return None
    # Where frost is rare, the "first fall frost" can fall in January of the next year.
    if out["first_frost"] <= out["safe_date"]:
        out["first_frost"] = month_day(frost.first, year + 1)
    return out


def default_plan_year(frost: Frost | None, today: date | None = None) -> int:
    """Plan for this year until the average first fall frost has passed, then for next year."""
    today = today or date.today()
    first = month_day(frost.first, today.year) if frost and frost.first else date(today.year, 10, 15)
    return today.year if today < first else today.year + 1


def onion_type(lat: float | None) -> str | None:
    """Which bulb onions suit a latitude, by day length (extension rule of thumb)."""
    if lat is None:
        return None
    if lat >= 37:
        return "long-day"
    if lat >= 34:
        return "intermediate-day"
    return "short-day"
