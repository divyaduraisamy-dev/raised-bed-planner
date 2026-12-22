"""Allowed values in the plant data (docs/PLANT_SCHEMA.md), shared by the app and the checker."""

# The starter list: 17 vegetables, 7 herbs, 1 fruit and 3 helper flowers.
PLANT_IDS = (
    "tomato", "pepper", "cucumber", "zucchini", "bush_bean", "pole_bean", "pea",
    "lettuce", "spinach", "kale", "swiss_chard", "broccoli",
    "carrot", "radish", "beet", "onion", "garlic",
    "basil", "parsley", "cilantro", "dill", "chives", "thyme", "rosemary",
    "strawberry",
    "marigold", "nasturtium", "sweet_alyssum",
)

KINDS = ("vegetable", "herb", "fruit", "flower")

# key: (plain name, the name gardeners also use)
FAMILIES = {
    "nightshade": ("Tomato family", "nightshades"),
    "cabbage": ("Cabbage family", "brassicas"),
    "squash": ("Squash family", "cucurbits"),
    "legume": ("Bean and pea family", "legumes"),
    "onion": ("Onion family", "alliums"),
    "carrot": ("Carrot family", "umbellifers"),
    "beet": ("Beet and spinach family", "amaranths"),
    "daisy": ("Daisy family", "asters"),
    "mint": ("Mint family", "mints"),
    "rose": ("Rose family", "roses"),
    "nasturtium": ("Nasturtium family", "nasturtiums"),
}

LEVELS = ("easy", "moderate", "challenging")
LIFE_CYCLES = ("annual", "biennial", "perennial", "tender_perennial")
SEASONS = ("cool", "warm")
FROST = ("hardy", "half_hardy", "tender")
WATER_NEEDS = ("low", "medium", "high")
FEED_NEEDS = ("light", "medium", "heavy")
METHODS = ("transplant", "direct_sow", "cloves", "sets", "plants")
ANCHORS = ("last_frost", "safe_date", "first_frost")
HARVEST_FROM = ("transplant", "sowing", "planting")
PROBLEM_TYPES = ("pest", "disease", "disorder")
PER_SQUARE = (1, 2, 4, 8, 9, 16)

RELATIONS = ("good", "avoid", "watch")
WHY = (
    "helper_insects", "trap_crop", "repels_pests", "shade", "space", "timing",
    "shared_pests", "shared_disease", "growth", "flavor", "soil",
)
EVIDENCE = {
    "research": "Shown in research",
    "practical": "Practical reason",
    "mixed": "Mixed evidence",
    "tradition": "Tradition, not proven",
}

# Organic sprays and baits, offered only after the hands-on fixes (data/organic.json).
ORGANIC_KEYS = (
    "insecticidal_soap", "horticultural_oil", "bt", "kaolin_clay", "iron_phosphate", "potassium_bicarbonate",
)
