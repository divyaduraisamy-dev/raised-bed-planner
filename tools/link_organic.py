"""Point each plant problem at the organic options that fit it (data/organic.json keys).

    uv run python tools/link_organic.py          # show what would change
    uv run python tools/link_organic.py --write  # write it into data/plants/*.json

Rules go by the problem's name. Growing problems (disorders) never get sprays, and neither do
swallowtail caterpillars, which become butterflies.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLANTS = ROOT / "data" / "plants"

SOFT = ["insecticidal_soap", "horticultural_oil"]
RULES: list[tuple[tuple[str, ...], list[str]]] = [
    (("aphid", "spider mite", "squash bug"), SOFT),
    (("hornworm", "cabbage worm", "looper"), ["bt"]),
    (("flea beetle", "cucumber beetle"), ["kaolin_clay"]),
    (("slug",), ["iron_phosphate"]),
    (("powdery mildew",), ["potassium_bicarbonate", "horticultural_oil"]),
]
NEVER = ("swallowtail",)


def options_for(problem: dict) -> list[str] | None:
    name = problem["name"].lower()
    if problem["type"] == "disorder" or any(w in name for w in NEVER):
        return None
    found: list[str] = []
    for words, keys in RULES:
        if any(w in name for w in words):
            found += [k for k in keys if k not in found]
    return found or None


def main(argv: list[str]) -> int:
    write = "--write" in argv
    for path in sorted(PLANTS.glob("*.json")):
        plant = json.loads(path.read_text())
        changed = False
        for pr in plant["problems"]:
            new = options_for(pr)
            if pr.get("organic") != new:
                changed = True
                print(f"{path.stem}: {pr['name']} -> {new}")
                if new:
                    pr["organic"] = new
                else:
                    pr.pop("organic", None)
        if changed and write:
            path.write_text(json.dumps(plant, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
