"""Check plant files and data/neighbors.json against docs/PLANT_SCHEMA.md.

    uv run python tools/check_data.py tomato pepper     # some plants
    uv run python tools/check_data.py --neighbors       # neighbors.json only
    uv run python tools/check_data.py --organic         # organic.json only
    uv run python tools/check_data.py --all             # everything, and nothing missing

Exits with status 1 if anything has an error. Warnings don't fail the check.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from garden import schema as S  # noqa: E402

PLANTS = ROOT / "data" / "plants"
NEIGHBORS = ROOT / "data" / "neighbors.json"
ORGANIC = ROOT / "data" / "organic.json"
# Left out of the organic options on purpose (they also harm bees, build up in soil or burn leaves).
EXCLUDED = re.compile(r"pyreth|spinosad|copper|sulfur|sulphur|diatomaceous|carbaryl|sevin|malathion|permethrin", re.I)

EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
DASHES = re.compile("[\u2013\u2014]")
KEY = re.compile(r"^[a-z][a-z_]*$")
# Pesticide products are left out of the advice on purpose, including "natural" ones.
PRODUCTS = re.compile(
    r"neem|insecticidal soap|diatomaceous|pyreth|spinosad|carbaryl|sevin|malathion|permethrin|"
    r"bacillus thuringiensis|\bBt\b|copper (spray|fungicide)|sulfur (spray|dust)|fungicide|"
    r"insecticide|pesticide spray|horticultural oil|dormant oil",
    re.IGNORECASE,
)


def strings(obj, path=""):
    """Every string in a JSON value, with where it is."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from strings(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from strings(v, f"{path}[{i}]")


def is_int(v, lo=None, hi=None):
    return isinstance(v, int) and not isinstance(v, bool) and (lo is None or v >= lo) and (hi is None or v <= hi)


def is_pair(v, lo=None, hi=None):
    return isinstance(v, list) and len(v) == 2 and all(is_int(x, lo, hi) for x in v)


def text_checks(data, err, warn, skip=("sources",)):
    for where, s in strings(data):
        if where.split(".")[0].split("[")[0] in skip or ".organic[" in where:
            continue  # sources, and the option keys a problem points to
        if EMOJI.search(s):
            err(f"{where}: has an emoji")
        if DASHES.search(s):
            err(f"{where}: has an em or en dash; use a comma, colon or period")
        if len(s) > 320:
            warn(f"{where}: long text ({len(s)} characters)")
        if PRODUCTS.search(s) and not re.search(r"\b(no|never|don't|avoid|without)\b", s, re.I):
            err(f"{where}: mentions a pesticide product: {PRODUCTS.search(s).group(0)!r}")


def check_sources(sources, err, minimum=2, distinct=2):
    if not isinstance(sources, list) or len(sources) < minimum:
        err(f"sources: needs at least {minimum}")
        return
    publishers = set()
    for i, src in enumerate(sources):
        if not isinstance(src, dict):
            err(f"sources[{i}]: not an object")
            continue
        for k in ("title", "publisher", "url"):
            if not isinstance(src.get(k), str) or not src.get(k):
                err(f"sources[{i}].{k}: missing")
        if isinstance(src.get("url"), str) and not src["url"].startswith(("https://", "http://")):
            err(f"sources[{i}].url: not a web address")
        publishers.add(str(src.get("publisher", "")).strip().lower())
    if len(publishers) < distinct:
        err(f"sources: needs {distinct} different publishers")


def check_timing(name, t, err, frost):
    if t is None:
        return
    if not isinstance(t, dict) or t.get("anchor") not in S.ANCHORS or not is_pair(t.get("weeks"), -30, 30):
        err(f"planting.{name}: needs an anchor ({', '.join(S.ANCHORS)}) and weeks [earliest, latest]")
        return
    if t["weeks"][0] > t["weeks"][1]:
        err(f"planting.{name}.weeks: earliest comes after latest")
    if name in ("plant_out", "direct_sow") and frost == "tender" and t["anchor"] == "last_frost":
        err(f"planting.{name}: tender plants should be timed from safe_date")


def check_plant(pid: str):
    errors: list[str] = []
    warnings: list[str] = []
    err, warn = errors.append, warnings.append
    path = PLANTS / f"{pid}.json"
    if not path.exists():
        return [f"missing file {path.relative_to(ROOT)}"], []
    try:
        p = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        return [f"not valid JSON: {e}"], []

    required = (
        "id name plural short kind family_key summary beginner life_cycle hardy_zones season frost "
        "sun size spacing depth_in water feeding planting days_to_harvest harvest_weeks stages "
        "problems harvest tips sources"
    ).split()
    for k in required:
        if k not in p:
            err(f"{k}: missing")
    if errors:
        return errors, warnings

    if p["id"] != pid or not KEY.match(pid):
        err("id: must match the file name, lowercase letters and underscores")
    if pid not in S.PLANT_IDS:
        warn("id: not in the starter list (garden/schema.py PLANT_IDS)")
    for k in ("name", "plural", "short", "summary"):
        if not isinstance(p[k], str) or not p[k].strip():
            err(f"{k}: missing text")
    if isinstance(p["short"], str) and len(p["short"]) > 10:
        err("short: at most 10 characters")

    for k, allowed in (("kind", S.KINDS), ("family_key", tuple(S.FAMILIES)), ("life_cycle", S.LIFE_CYCLES),
                       ("season", S.SEASONS), ("frost", S.FROST)):
        if p[k] not in allowed:
            err(f"{k}: {p[k]!r} is not one of {', '.join(allowed)}")

    b = p["beginner"]
    if not isinstance(b, dict) or b.get("level") not in S.LEVELS or not isinstance(b.get("note"), str):
        err(f"beginner: needs level ({', '.join(S.LEVELS)}) and note")

    hz = p["hardy_zones"]
    if hz is not None and not (is_pair(hz, 1, 13) and hz[0] <= hz[1]):
        err("hardy_zones: null or [coldest, warmest] zone numbers")
    if p["life_cycle"] in ("perennial", "tender_perennial") and hz is None:
        err("hardy_zones: perennials need their zone range")

    sun = p["sun"]
    if not isinstance(sun, dict) or not is_int(sun.get("min_hours"), 2, 12) or not isinstance(sun.get("part_shade_ok"), bool):
        err("sun: needs min_hours (2 to 12) and part_shade_ok (true/false)")

    size = p["size"]
    if not isinstance(size, dict) or not is_pair(size.get("height_in"), 1, 144):
        err("size.height_in: [low, high] inches")
    elif size["height_in"][0] > size["height_in"][1]:
        err("size.height_in: low is above high")
    if isinstance(size, dict):
        if size.get("trellis") is not None and not isinstance(size.get("trellis"), str):
            err("size.trellis: null or a sentence")
        if not isinstance(size.get("sprawls"), bool):
            err("size.sprawls: true or false")

    sp = p["spacing"]
    if not isinstance(sp, dict) or sp.get("per_square") not in S.PER_SQUARE:
        err(f"spacing.per_square: one of {S.PER_SQUARE}")
    else:
        fp = sp.get("footprint", [1, 1])
        if not is_pair(fp, 1, 3):
            err("spacing.footprint: [columns, rows], 1 to 3 each")
        elif fp != [1, 1] and sp["per_square"] != 1:
            err("spacing: a plant bigger than one square uses per_square 1")
        if not isinstance(sp.get("inches_apart"), (int, float)) or not 1 <= sp["inches_apart"] <= 72:
            err("spacing.inches_apart: a number of inches")

    d = p["depth_in"]
    if not isinstance(d, dict) or not is_int(d.get("min"), 4, 36) or not is_int(d.get("best"), 4, 48) or d["min"] > d["best"]:
        err("depth_in: min and best inches, min no more than best")

    w = p["water"]
    if not isinstance(w, dict) or w.get("need") not in S.WATER_NEEDS or not isinstance(w.get("note"), str):
        err(f"water: needs need ({', '.join(S.WATER_NEEDS)}) and note")

    stage_keys: list[str] = []
    stages = p["stages"]
    if not isinstance(stages, list) or len(stages) < 2:
        err("stages: at least two")
    else:
        last_day = -1
        for i, st in enumerate(stages):
            if not isinstance(st, dict):
                err(f"stages[{i}]: not an object")
                continue
            key = st.get("key")
            if not isinstance(key, str) or not KEY.match(key):
                err(f"stages[{i}].key: short lowercase word")
            elif key in stage_keys:
                err(f"stages[{i}].key: {key!r} used twice")
            else:
                stage_keys.append(key)
            if not is_int(st.get("day"), 0, 400):
                err(f"stages[{i}].day: whole number of days")
            elif i == 0 and st["day"] != 0:
                err("stages[0].day: the first stage starts on day 0")
            elif st["day"] <= last_day:
                err(f"stages[{i}].day: must come after the stage before it")
            else:
                last_day = st["day"]
            for k in ("name", "what_happens"):
                if not isinstance(st.get(k), str) or not st.get(k):
                    err(f"stages[{i}].{k}: missing")
            for k in ("care", "watch_for"):
                v = st.get(k)
                if not isinstance(v, list) or len(v) > 3 or not all(isinstance(x, str) for x in v):
                    err(f"stages[{i}].{k}: a list of up to 3 short items")

    f = p["feeding"]
    if not isinstance(f, dict) or f.get("need") not in S.FEED_NEEDS or not isinstance(f.get("steps"), list):
        err(f"feeding: needs need ({', '.join(S.FEED_NEEDS)}) and steps")
    else:
        for i, step in enumerate(f["steps"]):
            if not isinstance(step, dict) or not isinstance(step.get("what"), str):
                err(f"feeding.steps[{i}]: needs stage and what")
            elif step.get("stage") not in ["planting", *stage_keys]:
                err(f"feeding.steps[{i}].stage: {step.get('stage')!r} is not 'planting' or a stage key")

    pl = p["planting"]
    if not isinstance(pl, dict):
        err("planting: missing")
    else:
        methods = pl.get("methods")
        if not isinstance(methods, list) or not methods or not set(methods) <= set(S.METHODS):
            err(f"planting.methods: any of {', '.join(S.METHODS)}")
            methods = []
        si = pl.get("start_indoors")
        if si is not None and not (isinstance(si, dict) and is_pair(si.get("weeks_before_last_frost"), 0, 20)
                                   and si["weeks_before_last_frost"][0] >= si["weeks_before_last_frost"][1]):
            err("planting.start_indoors: null or {weeks_before_last_frost: [more, fewer]}")
        for name in ("plant_out", "direct_sow"):
            check_timing(name, pl.get(name), err, p["frost"])
        fall = pl.get("fall")
        if fall is not None:
            if not isinstance(fall, dict) or fall.get("anchor") != "first_frost" or not is_pair(fall.get("weeks"), -30, 30):
                err("planting.fall: {anchor: first_frost, weeks: [..], method, note}")
            elif fall["weeks"][0] > fall["weeks"][1]:
                err("planting.fall.weeks: earliest comes after latest")
            if isinstance(fall, dict) and fall.get("method") not in ("direct_sow", "transplant", "cloves", "plants", "sets"):
                err("planting.fall.method: direct_sow, transplant, cloves, sets or plants")
        if not any(pl.get(k) for k in ("plant_out", "direct_sow", "fall")):
            err("planting: needs at least one of plant_out, direct_sow or fall")
        if any(m in methods for m in ("transplant", "sets", "plants")) and not pl.get("plant_out") and not (fall and fall.get("method") in ("transplant", "sets", "plants")):
            err("planting.plant_out: needed for transplant, sets or plants")
        if "direct_sow" in methods and not pl.get("direct_sow") and not (fall and fall.get("method") == "direct_sow"):
            err("planting.direct_sow: needed when direct_sow is a method")
        if "transplant" in methods and si is None:
            warn("planting.start_indoors: transplants usually have a seed starting window")
        sd = pl.get("succession_days")
        if sd is not None and not is_int(sd, 5, 60):
            err("planting.succession_days: null or 5 to 60")
        st = pl.get("soil_temp_f")
        if st is not None and not (isinstance(st, dict) and is_int(st.get("min"), 25, 90) and is_pair(st.get("best"), 30, 100)):
            err("planting.soil_temp_f: null or {min, best: [low, high]}")

    dh = p["days_to_harvest"]
    if not isinstance(dh, dict) or dh.get("from") not in S.HARVEST_FROM or not is_pair(dh.get("days"), 10, 400) or dh["days"][0] > dh["days"][1]:
        err(f"days_to_harvest: from ({', '.join(S.HARVEST_FROM)}) and days [low, high]")
    if not is_int(p["harvest_weeks"], 1, 52):
        err("harvest_weeks: whole number of weeks, 1 to 52")

    probs = p["problems"]
    if not isinstance(probs, list) or not 2 <= len(probs) <= 8:
        err("problems: 2 to 8 of the most common ones")
    else:
        for i, pr in enumerate(probs):
            if not isinstance(pr, dict):
                err(f"problems[{i}]: not an object")
                continue
            if pr.get("type") not in S.PROBLEM_TYPES:
                err(f"problems[{i}].type: one of {', '.join(S.PROBLEM_TYPES)}")
            for k in ("name", "look_for", "gentle_fix"):
                if not isinstance(pr.get(k), str) or not pr.get(k):
                    err(f"problems[{i}].{k}: missing")
            sts = pr.get("stages")
            if not isinstance(sts, list) or not sts or not all(s in ["any", *stage_keys] for s in sts):
                err(f"problems[{i}].stages: stage keys of this plant, or ['any']")
            organic = pr.get("organic")
            if organic is not None:
                if not isinstance(organic, list) or not organic or not set(organic) <= set(S.ORGANIC_KEYS):
                    err(f"problems[{i}].organic: a list of keys from {', '.join(S.ORGANIC_KEYS)}")
                elif pr.get("type") == "disorder":
                    err(f"problems[{i}].organic: growing problems don't get sprays")
                elif "swallowtail" in str(pr.get("name", "")).lower():
                    err(f"problems[{i}].organic: swallowtail caterpillars become butterflies; no sprays")

    h = p["harvest"]
    if not isinstance(h, dict) or not isinstance(h.get("signs"), list) or not 1 <= len(h["signs"]) <= 4:
        err("harvest.signs: 1 to 4 signs")
    if isinstance(h, dict):
        for k in ("how", "often", "keep"):
            if not isinstance(h.get(k), str) or not h.get(k):
                err(f"harvest.{k}: missing")

    if not isinstance(p["tips"], list) or len(p["tips"]) > 3:
        err("tips: up to three")

    check_sources(p["sources"], err)
    text_checks(p, err, warn)
    return errors, warnings


def check_neighbors():
    errors: list[str] = []
    warnings: list[str] = []
    err, warn = errors.append, warnings.append
    if not NEIGHBORS.exists():
        return ["missing file data/neighbors.json"], []
    try:
        data = json.loads(NEIGHBORS.read_text())
    except json.JSONDecodeError as e:
        return [f"not valid JSON: {e}"], []
    pairs = data.get("pairs") if isinstance(data, dict) else None
    if not isinstance(pairs, list) or not pairs:
        return ["needs a non-empty 'pairs' list"], []
    seen = set()
    for i, pr in enumerate(pairs):
        where = f"pairs[{i}]"
        if not isinstance(pr, dict):
            err(f"{where}: not an object")
            continue
        a, b = pr.get("a"), pr.get("b")
        where = f"pairs[{i}] ({a}, {b})"
        for x in (a, b):
            if x not in S.PLANT_IDS:
                err(f"{where}: {x!r} is not a plant id")
        if a == b:
            err(f"{where}: a plant paired with itself")
        key = frozenset((a, b))
        if key in seen:
            err(f"{where}: this pair appears twice")
        seen.add(key)
        if pr.get("relation") not in S.RELATIONS:
            err(f"{where}.relation: good or avoid")
        if pr.get("why") not in S.WHY:
            err(f"{where}.why: one of {', '.join(S.WHY)}")
        if pr.get("evidence") not in S.EVIDENCE:
            err(f"{where}.evidence: one of {', '.join(S.EVIDENCE)}")
        if not isinstance(pr.get("reason"), str) or not pr["reason"].strip():
            err(f"{where}.reason: missing")
        sub_err = []
        check_sources(pr.get("sources"), sub_err.append, minimum=1, distinct=1)
        errors.extend(f"{where} {m}" for m in sub_err)
        sub_err, sub_warn = [], []
        text_checks({k: v for k, v in pr.items() if k != "sources"}, sub_err.append, sub_warn.append)
        errors.extend(f"{where} {m}" for m in sub_err)
        warnings.extend(f"{where} {m}" for m in sub_warn)
    return errors, warnings


def check_organic():
    errors: list[str] = []
    warnings: list[str] = []
    err, warn = errors.append, warnings.append
    if not ORGANIC.exists():
        return ["missing file data/organic.json"], []
    try:
        data = json.loads(ORGANIC.read_text())
    except json.JSONDecodeError as e:
        return [f"not valid JSON: {e}"], []
    safety = data.get("safety")
    if not isinstance(safety, list) or not safety or not all(isinstance(x, str) and x for x in safety):
        err("safety: a list of short sentences")
    check_sources(data.get("safety_sources"), err, minimum=1, distinct=1)
    options = data.get("options")
    if not isinstance(options, dict) or set(options) != set(S.ORGANIC_KEYS):
        err(f"options: exactly these keys: {', '.join(S.ORGANIC_KEYS)}")
        options = options if isinstance(options, dict) else {}
    for key, opt in options.items():
        if not isinstance(opt, dict):
            err(f"options.{key}: not an object")
            continue
        for k in ("name", "for", "how", "caution"):
            if not isinstance(opt.get(k), str) or not opt.get(k).strip():
                err(f"options.{key}.{k}: missing")
        sub = []
        check_sources(opt.get("sources"), sub.append)
        errors.extend(f"options.{key} {m}" for m in sub)
    for where, text in strings(data):
        if "sources" in where:
            continue
        if EMOJI.search(text):
            err(f"{where}: has an emoji")
        if DASHES.search(text):
            err(f"{where}: has an em or en dash; use a comma, colon or period")
        if EXCLUDED.search(text):
            err(f"{where}: names a product left out on purpose: {EXCLUDED.search(text).group(0)!r}")
        if len(text) > 320:
            warn(f"{where}: long text ({len(text)} characters)")
    return errors, warnings


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    targets: list[str] = []
    neighbors = False
    if "--all" in argv:
        targets = list(S.PLANT_IDS)
        extra = sorted(p.stem for p in PLANTS.glob("*.json") if p.stem not in S.PLANT_IDS)
        targets += extra
        neighbors = True
        organic = True
    else:
        targets = [a for a in argv if not a.startswith("--")]
        neighbors = "--neighbors" in argv
        organic = "--organic" in argv
    failed = False
    for pid in targets:
        errors, warnings = check_plant(pid)
        status = "OK" if not errors else "ERRORS"
        print(f"{pid}: {status}")
        for m in errors:
            print(f"  error: {m}")
        for m in warnings:
            print(f"  warning: {m}")
        failed |= bool(errors)
    if neighbors:
        errors, warnings = check_neighbors()
        print(f"neighbors.json: {'OK' if not errors else 'ERRORS'}")
        for m in errors:
            print(f"  error: {m}")
        for m in warnings:
            print(f"  warning: {m}")
        failed |= bool(errors)
    if organic:
        errors, warnings = check_organic()
        print(f"organic.json: {'OK' if not errors else 'ERRORS'}")
        for m in errors:
            print(f"  error: {m}")
        for m in warnings:
            print(f"  warning: {m}")
        failed |= bool(errors)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
