"""Recent rain, today's weather and the next two days, from Open-Meteo (https://open-meteo.com).

Open-Meteo is free for personal, non-commercial use and needs no account. Weather data by
Open-Meteo.com, licensed CC BY 4.0. Only the ZIP code's center point is sent, rounded to two
decimals (within about a mile), never an address. Answers are kept for 3 hours, so the app doesn't
ask again on every click.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date

from . import store

URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "garden-app (personal, non-commercial)"
KEEP_HOURS = 3


@dataclass(frozen=True)
class Day:
    day: date
    rain_in: float
    rain_chance: int | None
    high_f: float | None
    low_f: float | None


@dataclass(frozen=True)
class Weather:
    days: tuple[Day, ...]

    def on(self, d: date) -> Day | None:
        return next((x for x in self.days if x.day == d), None)

    def rain_between(self, start: date, end: date) -> float:
        """Rain that fell from start to end, both days included."""
        return round(sum(x.rain_in for x in self.days if start <= x.day <= end), 2)

    def last_soaking(self, before: date, inches: float = 0.5) -> date | None:
        """The most recent day before `before` with at least this much rain."""
        wet = [x.day for x in self.days if x.day < before and x.rain_in >= inches]
        return max(wet) if wet else None


def parse(data: dict) -> Weather | None:
    daily = data.get("daily") if isinstance(data, dict) else None
    if not daily or "time" not in daily:
        return None
    days = []
    for i, t in enumerate(daily["time"]):
        def pick(name):
            values = daily.get(name) or []
            return values[i] if i < len(values) else None

        rain = pick("precipitation_sum")
        days.append(Day(date.fromisoformat(t), float(rain or 0.0), pick("precipitation_probability_max"),
                        pick("temperature_2m_max"), pick("temperature_2m_min")))
    return Weather(tuple(days))


def fetch(lat: float, lon: float) -> Weather | None:
    """The past 7 days, today and 2 more days. None if the weather can't be reached."""
    lat, lon = round(lat, 2), round(lon, 2)
    key = f"weather:{lat}:{lon}:{date.today().isoformat()}"
    cached = store.cache_get(key, KEEP_HOURS)
    if cached is not None:
        return parse(cached)
    query = urllib.parse.urlencode({
        "latitude": lat,
        "longitude": lon,
        "daily": "precipitation_sum,precipitation_probability_max,temperature_2m_max,temperature_2m_min",
        "past_days": 7,
        "forecast_days": 3,
        "temperature_unit": "fahrenheit",
        "precipitation_unit": "inch",
        "timezone": "auto",
    })
    try:
        req = urllib.request.Request(f"{URL}?{query}", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    weather = parse(data)
    if weather:
        store.cache_set(key, data)
    return weather
