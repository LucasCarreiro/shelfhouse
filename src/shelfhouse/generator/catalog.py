from typing import NamedTuple


class Family(NamedTuple):
    category: str
    item: str
    lowest_price: int
    highest_price: int
    variants: tuple[str, ...]


class Place(NamedTuple):
    code: str
    town: str
    region: str
    receipts_per_day: float
    open_on_sundays: bool


COOKWARE = "Cookware"
TABLEWARE = "Tableware"
STORAGE = "Storage"
LINENS = "Linens"
CLEANING = "Cleaning"
APPLIANCES = "Small appliances"

CATEGORIES = (COOKWARE, TABLEWARE, STORAGE, LINENS, CLEANING, APPLIANCES)

SIZES = ("16 cm", "20 cm", "24 cm", "28 cm")
COLORS = ("white", "blue", "sage", "terracotta")
VOLUMES = ("0.5 L", "1 L", "2 L", "5 L")
PACKS = ("single", "pack of 3", "pack of 6")

FAMILIES = (
    Family(COOKWARE, "Enamel saucepan", 6990, 15990, SIZES),
    Family(COOKWARE, "Cast iron skillet", 11990, 28990, SIZES),
    Family(COOKWARE, "Nonstick frying pan", 5990, 13990, SIZES),
    Family(COOKWARE, "Stockpot with lid", 14990, 32990, ("8 L", "12 L", "20 L")),
    Family(COOKWARE, "Baking tray", 2490, 6990, ("small", "medium", "large")),
    Family(COOKWARE, "Beech wooden spoon", 890, 1990, PACKS),
    Family(COOKWARE, "Chef knife", 4990, 18990, ("15 cm", "20 cm", "25 cm")),
    Family(TABLEWARE, "Stoneware dinner plate", 1990, 4990, COLORS),
    Family(TABLEWARE, "Stoneware bowl", 1590, 3990, COLORS),
    Family(TABLEWARE, "Espresso cup and saucer", 1490, 3490, COLORS),
    Family(TABLEWARE, "Water glass", 690, 2990, PACKS),
    Family(TABLEWARE, "Wine glass", 1290, 5990, PACKS),
    Family(TABLEWARE, "Steel cutlery set", 8990, 34990, ("16 pieces", "24 pieces", "48 pieces")),
    Family(TABLEWARE, "Serving platter", 4990, 12990, COLORS),
    Family(STORAGE, "Airtight container", 1490, 5490, VOLUMES),
    Family(STORAGE, "Glass jar", 990, 3990, VOLUMES),
    Family(STORAGE, "Stackable crate", 2990, 7990, ("small", "medium", "large")),
    Family(STORAGE, "Drawer organizer", 1990, 5990, ("3 slots", "5 slots", "8 slots")),
    Family(STORAGE, "Wire shelf", 7990, 25990, ("3 levels", "4 levels", "5 levels")),
    Family(LINENS, "Cotton tablecloth", 4990, 15990, COLORS),
    Family(LINENS, "Kitchen towel", 1290, 3990, PACKS),
    Family(LINENS, "Linen napkin", 1490, 6990, PACKS),
    Family(LINENS, "Wool throw", 12990, 24990, COLORS),
    Family(LINENS, "Oven mitt", 1990, 2990, COLORS),
    Family(CLEANING, "Dish brush", 790, 1990, PACKS),
    Family(CLEANING, "Microfiber cloth", 690, 2490, PACKS),
    Family(CLEANING, "Flat mop", 5990, 11990, ("35 cm", "45 cm")),
    Family(CLEANING, "Bucket with wringer", 4990, 13990, ("10 L", "14 L")),
    Family(CLEANING, "Waste bin", 3990, 24990, ("8 L", "20 L", "50 L")),
    Family(APPLIANCES, "Electric kettle", 9990, 24990, ("1 L", "1.7 L")),
    Family(APPLIANCES, "Stick blender", 12990, 29990, ("400 W", "800 W")),
    Family(APPLIANCES, "Toaster", 11990, 27990, ("2 slices", "4 slices")),
    Family(APPLIANCES, "Kitchen scale", 5990, 14990, ("5 kg", "10 kg")),
    Family(APPLIANCES, "Stand mixer", 49990, 159990, ("4 L", "7 L")),
)

UNREGISTERED_FAMILIES = (
    Family(TABLEWARE, "Ceramic mug, sample", 1990, 2990, ("white",)),
    Family(STORAGE, "Bamboo box, sample", 3990, 4990, ("small",)),
    Family(CLEANING, "Refill soap, sample", 990, 1490, ("1 L",)),
)

SEASONS = {
    COOKWARE: (0.9, 0.9, 1.0, 1.0, 1.4, 1.1, 1.1, 1.0, 1.0, 1.0, 1.1, 1.2),
    TABLEWARE: (0.8, 0.8, 0.9, 1.0, 1.3, 0.9, 0.9, 0.9, 1.0, 1.0, 1.2, 1.8),
    STORAGE: (1.6, 1.3, 1.1, 1.0, 0.9, 0.9, 0.9, 1.0, 1.0, 1.0, 0.9, 0.8),
    LINENS: (0.6, 0.6, 0.8, 1.1, 1.4, 1.7, 1.7, 1.4, 0.9, 0.8, 0.8, 1.1),
    CLEANING: (1.2, 1.1, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.1),
    APPLIANCES: (0.7, 0.7, 0.8, 0.9, 1.5, 1.1, 1.1, 1.0, 0.9, 0.9, 1.9, 1.5),
}

PLACES = (
    Place("S01", "Porto Lume", "Coast", 38, True),
    Place("S02", "Barra do Orim", "Coast", 27, True),
    Place("S03", "Vila Andara", "Coast", 22, False),
    Place("S04", "Serra Vedana", "Highlands", 24, True),
    Place("S05", "Monte Cassim", "Highlands", 17, False),
    Place("S06", "Campo Alvor", "Interior", 21, False),
    Place("S07", "Santa Lívora", "Interior", 15, False),
    Place("S08", "Alto Meridão", "Interior", 12, False),
)

REP_FIRST_NAMES = ("Aline", "Bento", "Caio", "Débora", "Elisa", "Fábio", "Heitor", "Íris")
REP_LAST_NAMES = (
    "Amaral",
    "Brandão",
    "Cordeiro",
    "Falcão",
    "Guedes",
    "Medeiros",
    "Paiva",
    "Queiroz",
)

CUSTOMER_KINDS = ("Hotel", "Restaurant", "Café", "School", "Catering", "Guesthouse", "Clinic")
CUSTOMER_FIRST_WORDS = tuple(
    "Amber Birch Cedar Copper Dawn Ember Fern Garnet Harbor Indigo "
    "Juniper Lantern Maple Meadow Opal Pebble Quartz River Saffron Willow".split()
)
CUSTOMER_LAST_WORDS = tuple(
    "Bay Bridge Corner Court Field Garden Gate Hill "
    "House Lane Mill Orchard Point Square Terrace Yard".split()
)
