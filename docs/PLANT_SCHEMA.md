# Plant data format

Each plant has one JSON file: `data/plants/<id>.json`. How plants pair up as neighbors is in
`data/neighbors.json` (format at the end). Check your files with:

```bash
uv run python tools/check_data.py tomato pepper      # some plants
uv run python tools/check_data.py --all              # every plant and neighbors.json
```

## Writing rules

- Write for someone gardening for the first time. Use plain words and short sentences. If you use
  a garden term, explain it in passing: "harden off (get seedlings used to outdoor sun and wind)".
- Use your own words. Take facts from university extension services and similar public research
  sources, but never copy their sentences.
- Check every number (spacing, depth, timing, days to harvest, zones) against at least two
  independent sources. If they disagree, use a range that covers both or the more common value,
  and say so in your report.
- These plants grow in raised beds. Say where that changes the advice: raised beds warm up sooner
  in spring and dry out faster in summer.
- Pest and disease fixes are hands-on only: pick pests off by hand, knock them off with a spray
  of water, use row covers, remove sick leaves, space plants for airflow, water the soil rather
  than the leaves, mulch, choose resistant varieties, use trap plants, or change the timing.
  Don't name a spray, bait or other pesticide product in a plant file. The few organic options the
  app offers live in data/organic.json (see the end of this file), and a problem points to them with
  its `organic` list. For a serious problem, say to ask the local extension office.
- No emojis. No em dashes or en dashes: use commas, colons or periods. Hyphens in normal words
  ("well-drained") are fine.
- Keep text short. A note is one or two sentences. A list has at most four items.
- Cite only pages you actually opened.

## Timing words

Planting times are given in weeks relative to one of three dates. The app works out each
gardener's dates from their ZIP code.

| Anchor        | Meaning |
| ------------- | ------- |
| `last_frost`  | Average last spring frost. In half of all years a frost still comes after it. |
| `safe_date`   | Spring frost is unlikely after this: 9 years in 10 the last frost comes before it. Tender plants (`"frost": "tender"`) go outside on or after this date. |
| `first_frost` | Average first fall frost. |

`"weeks": [earliest, latest]`: negative numbers are weeks before the anchor, positive are after.
Example: `{"anchor": "last_frost", "weeks": [-4, -2]}` means 4 to 2 weeks before the average last
frost.

## Fields

FORMAT EXAMPLE ONLY. The values below are placeholders to show the shape, not advice.

```json
{
  "id": "example_plant",
  "name": "Example plant",
  "plural": "Example plants",
  "short": "Example",
  "kind": "vegetable",
  "family_key": "nightshade",
  "summary": "One or two plain sentences: what it is and why a beginner might grow it.",
  "beginner": {"level": "moderate", "note": "One sentence on what makes it easy or hard."},
  "life_cycle": "annual",
  "hardy_zones": null,
  "season": "warm",
  "frost": "tender",
  "sun": {"min_hours": 8, "part_shade_ok": false, "note": "Optional short note."},
  "size": {"height_in": [24, 36], "trellis": "Needs a stake or cage.", "sprawls": false},
  "spacing": {"per_square": 1, "footprint": [1, 1], "inches_apart": 18, "note": "Optional."},
  "depth_in": {"min": 12, "best": 18},
  "water": {"need": "medium", "note": "One or two sentences, raised bed specific if it matters."},
  "feeding": {
    "need": "heavy",
    "steps": [
      {"stage": "planting", "what": "Mix a few handfuls of compost into the square."},
      {"stage": "flowering", "what": "Scatter compost around the plant and water it in."}
    ]
  },
  "planting": {
    "methods": ["transplant"],
    "start_indoors": {"weeks_before_last_frost": [10, 8]},
    "plant_out": {"anchor": "safe_date", "weeks": [0, 2]},
    "direct_sow": null,
    "fall": null,
    "succession_days": null,
    "soil_temp_f": {"min": 60, "best": [70, 85]},
    "note": "Optional short note, for example about hardening off."
  },
  "days_to_harvest": {"from": "transplant", "days": [70, 85]},
  "harvest_weeks": 8,
  "stages": [
    {"key": "settling", "name": "Settling in", "day": 0,
     "what_happens": "One sentence.", "care": ["Short item."], "watch_for": ["Short item."]},
    {"key": "growing", "name": "Growing", "day": 14,
     "what_happens": "One sentence.", "care": ["Short item."], "watch_for": ["Short item."]},
    {"key": "flowering", "name": "Flowering", "day": 40,
     "what_happens": "One sentence.", "care": [], "watch_for": []},
    {"key": "harvest", "name": "Harvest", "day": 70,
     "what_happens": "One sentence.", "care": [], "watch_for": []}
  ],
  "problems": [
    {"name": "Example beetle", "type": "pest", "stages": ["growing", "flowering"],
     "look_for": "What it looks like and what the damage looks like.",
     "gentle_fix": "Hands-on fix."},
    {"name": "Example rot", "type": "disorder", "stages": ["any"],
     "look_for": "...", "gentle_fix": "..."}
  ],
  "harvest": {
    "signs": ["How to tell it is ready.", "Another sign."],
    "how": "How to pick it without hurting the plant.",
    "often": "How often to check or pick.",
    "keep": "How to store it."
  },
  "tips": ["Up to three short beginner tips."],
  "sources": [
    {"title": "Page title", "publisher": "University of Example Extension", "url": "https://..."},
    {"title": "Page title", "publisher": "Another University Extension", "url": "https://..."}
  ]
}
```

### Allowed values and rules

- `id`: lowercase letters and underscores, same as the file name.
- `short`: at most 10 characters (it is printed inside a one-foot square on the bed map).
- `kind`: `vegetable`, `herb`, `fruit`, `flower`.
- `family_key`: `nightshade` (tomato family), `cabbage` (brassicas, also radish and sweet
  alyssum), `squash` (cucurbits), `legume` (beans and peas), `onion` (alliums), `carrot`
  (carrot, parsley, dill, cilantro), `beet` (beet, chard, spinach), `daisy` (lettuce, marigold),
  `mint` (basil, thyme, rosemary), `rose` (strawberry), `nasturtium`.
- `beginner.level`: `easy`, `moderate`, `challenging`.
- `life_cycle`: `annual`, `biennial`, `perennial`, `tender_perennial`.
- `hardy_zones`: `[coldest, warmest]` USDA zone numbers where it lives through winter in the
  ground, for perennials and tender perennials (also for biennials if useful). `null` for annuals.
- `season`: `cool` or `warm`.
- `frost`: `hardy` (takes a hard frost), `half_hardy` (takes a light frost), `tender` (killed by
  frost).
- `sun.min_hours`: hours of direct sun a day it needs to do well.
- `size.height_in`: typical mature height range in inches. `size.trellis`: `null` or a short
  sentence about the support it needs. `size.sprawls`: `true` if it spills into neighboring
  squares without support.
- `spacing.per_square`: plants in one 1 by 1 ft square: 1, 2, 4, 8, 9 or 16. For a plant that
  needs more than one square, use `per_square: 1` and set `footprint` to the squares one plant
  covers, `[columns, rows]` (for example `[2, 2]`). `spacing.inches_apart`: spacing in inches for
  gardeners not using a grid.
- `depth_in`: soil depth in inches, the least it tolerates and what is best.
- `water.need`: `low`, `medium`, `high`. `feeding.need`: `light`, `medium`, `heavy`.
- `feeding.steps[].stage`: `planting` or one of this plant's stage keys.
- `planting.methods`: any of `transplant`, `direct_sow`, `cloves`, `sets`, `plants` (nursery
  plants or crowns).
- `planting.start_indoors`: `null` or `{"weeks_before_last_frost": [earliest, latest]}`.
- `planting.plant_out`, `planting.direct_sow`: `null` or `{"anchor": ..., "weeks": [..]}`.
  `plant_out` is for transplants, sets, cloves and nursery plants; `direct_sow` is for seeds
  sown in the bed. Tender plants use `safe_date`.
- `planting.fall`: `null`, or a fall planting window:
  `{"anchor": "first_frost", "weeks": [..], "method": "direct_sow" | "transplant" | "cloves",
  "note": "..."}`. Garlic's main planting goes here.
- `planting.succession_days`: `null` or how many days apart to sow again for a steady harvest.
- `planting.soil_temp_f`: `null` or the soil temperature for seeds to sprout,
  `{"min": n, "best": [low, high]}`.
- `days_to_harvest.from`: `transplant`, `sowing` or `planting` (cloves, sets, nursery plants).
- `harvest_weeks`: about how many weeks the harvest keeps going once it starts.
- `stages`: in order. `day` is days after the plant goes into the bed (sown, transplanted or
  planted), and the first stage is day 0. The last stage is usually `harvest`. Stage keys are
  short lowercase words. `care` and `watch_for` have at most 3 items each.
- `problems[].organic` (optional): keys from data/organic.json to offer when the hands-on fix isn't
  enough, for example `["insecticidal_soap", "horticultural_oil"]`. Never on a `disorder`, and never
  for swallowtail caterpillars, which become butterflies.
- `problems[].type`: `pest`, `disease`, `disorder` (like blossom end rot or bolting).
  `problems[].stages`: stage keys of this plant, or `["any"]`. Three to six problems, the most
  common ones for home gardens.
- `sources`: at least two, from different publishers.

## Neighbors: `data/neighbors.json`

```json
{
  "pairs": [
    {
      "a": "lettuce",
      "b": "sweet_alyssum",
      "relation": "good",
      "why": "helper_insects",
      "reason": "One or two plain sentences on why, in your own words.",
      "evidence": "research",
      "sources": [{"title": "...", "publisher": "...", "url": "https://..."}]
    }
  ]
}
```

- `a`, `b`: plant ids. Each pair appears once (order doesn't matter).
- `relation`: `good` (plant near each other), `avoid` (keep apart), or `watch` (they share pests or
  diseases: fine together, but check both and rotate them next year). For a `tradition` pair, the
  relation records what the charts claim, and the reason says it is unproven.
- `why`: `helper_insects` (draws pollinators or insects that eat pests), `trap_crop` (lures pests
  away), `repels_pests`, `shade`, `space`, `timing`, `shared_pests`, `shared_disease`, `growth`
  (one slows or harms the other's growth), `flavor`, `soil`.
- `evidence`, shown to gardeners in plain words:
  - `research`: trials or studies show the effect (say what they showed, briefly).
  - `practical`: a plain physical reason gardeners and extension services widely recommend
    (shade, space, timing, sharing a trellis).
  - `mixed`: some studies found an effect and others didn't, or it works only in certain setups.
  - `tradition`: common in companion planting charts, with little or no evidence.
- `sources`: at least one. `tradition` pairs may cite a source that says the claim is unproven.

## Organic options: `data/organic.json`

Six low-risk organic products, offered only after the hands-on fixes. Pyrethrin and spinosad (they
also kill bees and helpful insects), copper and sulfur (copper builds up in soil, sulfur burns
leaves in heat), diatomaceous earth and homemade sprays are left out on purpose.

```json
{
  "safety": ["Short plain sentences that apply to every spray or bait."],
  "safety_sources": [{"title": "...", "publisher": "...", "url": "https://..."}],
  "options": {
    "insecticidal_soap": {
      "name": "Insecticidal soap",
      "for": "Which pests or diseases it helps with, in plain words.",
      "how": "One or two sentences on using it well.",
      "caution": "One or two sentences on its risks and limits.",
      "sources": [{"title": "...", "publisher": "...", "url": "https://..."}]
    }
  }
}
```

- `options` has exactly these keys: `insecticidal_soap`, `horticultural_oil` (neem or horticultural
  oil), `bt` (Bacillus thuringiensis, caterpillars only), `kaolin_clay`, `iron_phosphate` (slug bait),
  `potassium_bicarbonate`.
- Generic ingredient names only, never brands. At least two sources from different publishers for
  each option, and at least one for the safety lines.
