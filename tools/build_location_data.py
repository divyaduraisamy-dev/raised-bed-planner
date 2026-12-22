"""Download the zone, frost date and ZIP code data, and build the small tables the app reads.

    uv run python tools/build_location_data.py            # download what's missing, then build
    uv run python tools/build_location_data.py --refresh  # download everything again first

Downloads go to data/raw/ (not in git). Downloading a new copy needs the user's OK.

Sources (credits are in data/location/NOTICE.md):
- USDA 2023 Plant Hardiness Zones by ZIP code, PRISM Group, Oregon State University.
  Copied unchanged to data/location/prism/ (its terms: free to share, don't alter the data,
  credit PRISM with its URL and the date the data was accessed).
- NOAA NCEI U.S. Climate Normals 1991-2020, annual/seasonal, all stations (public domain).
  Only the 32 F freeze dates are kept, in data/location/frost_stations.csv.
- US Census Bureau 2025 Gazetteer, ZIP Code Tabulation Areas (public domain).
  Only each ZIP's center point is kept, in data/location/zip_points.csv.
"""

from __future__ import annotations

import csv
import io
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "location"

PRISM = "https://prism.oregonstate.edu/phzm/data/2023/phzm_{area}_zipcode_2023.csv"
PRISM_AREAS = ("us", "ak", "hi", "pr")
NOAA = (
    "https://www.ncei.noaa.gov/data/normals-annualseasonal/1991-2020/archive/"
    "us-climate-normals_1991-2020_v1.0.1_annualseasonal_multivariate_by-station_c20230404.tar.gz"
)
CENSUS = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_zcta_national.zip"

# 32 F freeze dates. PRBLST: last spring freeze; PRBFST: first fall freeze. The FPnn number is a
# probability: for spring, FP10 is the date after which a freeze comes in only 1 year in 10.
FIELDS = {
    "spring_90": "ANN-TMIN-PRBLST-T32FP90",   # early: most years still freeze after this
    "spring_50": "ANN-TMIN-PRBLST-T32FP50",   # average last frost
    "spring_10": "ANN-TMIN-PRBLST-T32FP10",   # safe date: 9 years in 10 the last frost is earlier
    "fall_10": "ANN-TMIN-PRBFST-T32FP10",     # early first frost (1 year in 10 by this date)
    "fall_50": "ANN-TMIN-PRBFST-T32FP50",     # average first frost
    "fall_90": "ANN-TMIN-PRBFST-T32FP90",     # late first frost
    "season_50": "ANN-TMIN-PRBGSL-T32FP50",   # frost-free days in an average year
}

USER_AGENT = "garden-app data builder (personal, non-commercial)"


def fetch(url: str, dest: Path, refresh: bool) -> Path:
    if dest.exists() and not refresh:
        print(f"have   {dest.relative_to(ROOT)}")
        return dest
    print(f"fetch  {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
        shutil.copyfileobj(resp, out)
    tmp.rename(dest)
    print(f"saved  {dest.relative_to(ROOT)} ({dest.stat().st_size / 1e6:.1f} MB)")
    return dest


def build_prism(refresh: bool) -> int:
    folder = OUT / "prism"
    folder.mkdir(parents=True, exist_ok=True)
    rows = 0
    for area in PRISM_AREAS:
        raw = fetch(PRISM.format(area=area), RAW / f"phzm_{area}_zipcode_2023.csv", refresh)
        shutil.copyfile(raw, folder / raw.name)  # unchanged, as the terms ask
        with open(raw, newline="") as f:
            rows += sum(1 for _ in csv.DictReader(f))
    return rows


def parse_value(row: dict, field: str) -> tuple[str, str]:
    """(value, flag) with the padding trimmed."""
    return (row.get(field) or "").strip(), (row.get(f"meas_flag_{field}") or "").strip()


def build_frost(refresh: bool) -> tuple[int, dict]:
    raw = fetch(NOAA, RAW / NOAA.rsplit("/", 1)[1], refresh)
    out_rows = []
    counts = {"stations": 0, "dated": 0, "no_freeze": 0, "too_cold": 0, "other": 0}
    with tarfile.open(raw, "r:gz") as tar:
        for member in tar:
            if not member.isfile() or not member.name.endswith(".csv"):
                continue
            f = tar.extractfile(member)
            if f is None:
                continue
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"))
            row = next(reader, None)
            if not row or FIELDS["spring_50"] not in row:
                continue
            counts["stations"] += 1
            values = {k: parse_value(row, v) for k, v in FIELDS.items()}
            spring_val, spring_flag = values["spring_50"]
            fall_val, fall_flag = values["fall_50"]
            season_val, _ = values["season_50"]
            if spring_flag == "V" or fall_flag == "V":
                status = "too_cold"  # frost can come in any month
            elif "/" in spring_val and "/" in fall_val:
                status = "dated"
            elif spring_flag == "Y" and fall_flag == "Y" and season_val.startswith("365"):
                status = "no_freeze"  # no 32 F nights in the record: a 365-day season
            else:
                counts["other"] += 1
                continue
            counts[status] += 1
            out = {
                "station": row["STATION"].strip(),
                "name": row["NAME"].strip(),
                "lat": row["LATITUDE"].strip(),
                "lon": row["LONGITUDE"].strip(),
                "elevation_m": row["ELEVATION"].strip(),
                "status": status,
            }
            for key in FIELDS:
                val, _flag = values[key]
                out[key] = val if (status == "dated" and ("/" in val or key == "season_50")) else ""
            out_rows.append(out)
    out_rows.sort(key=lambda r: r["station"])
    with open(OUT / "frost_stations.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    return len(out_rows), counts


def build_zip_points(refresh: bool) -> int:
    raw = fetch(CENSUS, RAW / CENSUS.rsplit("/", 1)[1], refresh)
    with zipfile.ZipFile(raw) as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        text = z.read(name).decode("utf-8", errors="replace")
    first_line = text.split("\n", 1)[0]
    reader = csv.reader(io.StringIO(text), delimiter="|" if "|" in first_line else "\t")
    header = [h.strip().lstrip("\ufeff") for h in next(reader)]
    i_zip, i_lat, i_lon = header.index("GEOID"), header.index("INTPTLAT"), header.index("INTPTLONG")
    rows = []
    for r in reader:
        if len(r) > max(i_zip, i_lat, i_lon):
            rows.append((r[i_zip].strip().zfill(5), float(r[i_lat]), float(r[i_lon])))
    rows.sort()
    with open(OUT / "zip_points.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["zip", "lat", "lon"])
        for z_, lat, lon in rows:
            w.writerow([z_, f"{lat:.4f}", f"{lon:.4f}"])
    return len(rows)


def write_notice() -> None:
    accessed = date.today().strftime("%d %b %Y").lstrip("0")
    (OUT / "NOTICE.md").write_text(
        "# Where the location data comes from\n\n"
        "## Hardiness zones (`prism/`)\n\n"
        "2023 USDA Plant Hardiness Zone Map, ZIP code listings, prepared by the PRISM Group at\n"
        f"Oregon State University. PRISM Group, Oregon State University, https://prism.oregonstate.edu,\n"
        f"accessed {accessed}. Official map: https://planthardiness.ars.usda.gov\n\n"
        "The files are copied unchanged. Under PRISM's terms the datasets may be freely reproduced and\n"
        "redistributed, but the data may not be altered, and Oregon State University keeps ownership.\n"
        "Terms: https://prism.oregonstate.edu/phzm and https://prism.oregonstate.edu/terms\n\n"
        "## Frost dates (`frost_stations.csv`)\n\n"
        "NOAA National Centers for Environmental Information, U.S. Climate Normals 1991-2020,\n"
        "annual/seasonal normals by station (v1.0.1). Public domain. Kept: each station's location and\n"
        "its 32 F freeze dates at 90, 50 and 10 percent probability, plus the average growing season.\n"
        "https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals\n\n"
        "## ZIP code center points (`zip_points.csv`)\n\n"
        "US Census Bureau, 2025 Gazetteer Files, ZIP Code Tabulation Areas. Public domain. Used only on\n"
        "this computer, to find the weather station nearest each ZIP code.\n"
        "https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html\n"
    )


def main(argv: list[str]) -> int:
    refresh = "--refresh" in argv
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    zips = build_prism(refresh)
    print(f"zones: {zips} ZIP codes")
    n, counts = build_frost(refresh)
    print(f"frost: {n} stations kept {counts}")
    points = build_zip_points(refresh)
    print(f"zip points: {points}")
    write_notice()
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
