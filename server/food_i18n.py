"""Bilingual (Indonesian <-> English) food catalog translation and search helpers."""
import csv
import re
from functools import lru_cache
from .db import ROOT

# Exact English display names for all seeded foods in db/foods.csv (TKPI Kemenkes, USDA, MyFCD).
FOOD_EN_BY_ID: dict[str, str] = {
    "AP001": "White rice, cooked",
    "AP002": "Soft steamed rice (nasi tim)",
    "AP005": "Red rice, cooked",
    "AP010": "Young corn, boiled",
    "AP012": "Yellow corn kernels, boiled",
    "AP015": "Black glutinous rice, cooked",
    "AP017": "White glutinous rice, cooked",
    "CP060": "Soy milk",
    "CP061": "Tofu, raw",
    "CP062": "Fried tofu",
    "CP063": "Egg tofu",
    "CP076": "Fried tempeh",
    "CP077": "Soybean tempeh, raw",
    "173944": "Banana, fresh",
    "173424": "Boiled egg",
    "171477": "Chicken breast, skinless, roasted",
    "171413": "Olive oil",
    "DR008": "Spinach, fresh",
    "DR009": "Red spinach, fresh",
    "DR010": "Beetroot, fresh",
    "DR013": "Green beans, fresh",
    "DR016": "Choy sum, fresh",
    "167762": "Strawberries, fresh",
    "167765": "Watermelon, fresh",
    "169097": "Sweet orange, fresh",
    "169124": "Pineapple, fresh",
    "169705": "Whole oats, dry",
    "169910": "Mango, fresh",
    "169926": "Papaya, fresh",
    "170894": "Greek yogurt, plain, nonfat",
    "171075": "Chicken breast, with skin, roasted",
    "171474": "Chicken breast, with skin, raw",
    "171688": "Apple with skin, fresh",
    "171705": "Avocado, fresh",
    "171796": "Ground beef, 15% fat, raw",
    "172373": "Chicken drumstick, with skin, raw",
    "172376": "Chicken drumstick, skinless, roasted",
    "172385": "Chicken thigh, with skin, raw",
    "172388": "Chicken thigh, skinless, roasted",
    "172470": "Peanut butter, smooth, unsalted",
    "173044": "Guava, fresh",
    "173612": "Chicken drumstick, with skin, roasted",
    "173614": "Chicken drumstick, skinless, raw",
    "173625": "Chicken thigh, with skin, roasted",
    "173627": "Chicken thigh, skinless, raw",
    "174030": "Ground beef, 10% fat, raw",
    "174216": "Blue mussels, raw",
    "174223": "Squid, raw",
    "174266": "Peanut butter, smooth, salted",
    "175168": "Atlantic salmon, farmed, dry-heat cooked",
    "175176": "Tilapia, raw",
    "175177": "Tilapia, dry-heat cooked",
    "171077": "Chicken breast, boneless & skinless, raw",
    "175179": "Shrimp, raw",
    "175180": "Shrimp, cooked",
    "173905": "Oatmeal, cooked with water, unsalted",
    "171287": "Whole chicken egg (plain, no oil)",
    "167755": "Raspberries, fresh",
    "171711": "Blueberries, fresh",
    "173946": "Blackberries, fresh",
    "171284": "Plain whole-milk yogurt",
    "171016": "Sesame oil",
    "174529": "Oyster sauce, ready-to-use",
    "174277": "Soy sauce (shoyu, soy & wheat)",
    "168556": "Tomato ketchup",
    "172234": "Yellow mustard, prepared",
    "173469": "Apple cider vinegar",
    "BP045": "Fried shrimp crackers (kerupuk udang)",
    "BP042": "Fried fish crackers (kerupuk kemplang)",
    "BP044": "Fried yellow noodle crackers (kerupuk mie)",
    "MY221010": "Fried noodles (mie goreng, cooked wheat noodles)",
    "EST-BP044": "Crackers (estimate from fried noodle crackers)",
    "DR034": "Water spinach (kangkung), fresh",
    "DR035": "Stir-fried water spinach (kangkung)",
    "DR066": "Napa cabbage, fresh",
    "DR065": "Mustard greens, fresh",
    "170390": "Bok choy, fresh",
    "DR024": "Cassava leaves, boiled",
    "DR022": "Papaya leaves, fresh",
    "DR019": "Katuk leaves, fresh",
    "DR020": "Moringa leaves, fresh",
    "DR069": "Green lettuce, fresh",
    "DR070": "Celery, fresh",
    "DR038": "Lemon basil (kemangi), fresh",
    "DR029": "Yellow velvetleaf (genjer), fresh",
    "DR042": "White cabbage, fresh",
    "169977": "Red cabbage, fresh",
    "DR005": "Spinach, boiled",
    "170379": "Broccoli, fresh",
    "170380": "Broccoli, steamed / boiled",
    "169986": "Cauliflower, fresh",
    "DR078": "Carrots, fresh",
    "170394": "Carrots, boiled",
    "DR033": "Yardlong beans, fresh",
    "DR014": "Green beans, boiled",
    "DR074": "Purple eggplant, fresh",
    "DR046": "Chayote squash, fresh",
    "DR045": "Pumpkin, fresh",
    "DR050": "Cucumber, fresh",
    "DR075": "Red tomato, fresh",
    "DR057": "Bitter melon, fresh",
    "DR055": "Luffa (ridge gourd), fresh",
    "170108": "Red bell pepper, fresh",
    "170427": "Green bell pepper, fresh",
    "169260": "Okra, fresh",
    "DR032": "Baby corn, fresh",
    "168389": "Asparagus, fresh",
    "DR052": "Young jackfruit, fresh",
    "DR072": "Mung bean sprouts, fresh",
    "DR073": "Soybean sprouts, fresh",
    "DR060": "Bamboo shoots, fresh",
    "DR048": "White radish (daikon), fresh",
    "DR031": "Oyster mushrooms, fresh",
    "DR030": "Wood ear mushrooms, fresh",
    "169251": "Button mushrooms (champignon), fresh",
    "168411": "Edamame, boiled",
    "DR058": "Stink beans (petai), fresh",
    "BP010": "Boiled potatoes",
    "BP021": "Yellow sweet potato, boiled",
    "BP023": "Purple sweet potato, steamed",
    "BP016": "Cassava, boiled",
    "DR101": "Tamarind vegetable soup (sayur asem)",
    "DR102": "Clear vegetable soup (sayur sop)",
    "DR103": "Stir-fried mixed vegetables in broth (capcay)",
    "DR104": "Gado-gado (steamed vegetables with peanut sauce)",
    "DR105": "Stir-fried green beans & carrots",
    "EP015": "Mackerel (ikan kembung), fresh",
    "EP016": "Grilled mackerel (ikan kembung)",
    "EP028": "Mackerel tuna (ikan tongkol), fresh",
    "EP018": "Fried catfish (ikan lele)",
    "CP078": "Steamed tempeh",
    "CP064": "Steamed tofu",
    "FP005": "Omelette (telur dadar)",
    "FP006": "Fried egg (sunny-side up)",
}

# Multi-word & single-word fallback translation rules for community/OFF/AI Indonesian food names.
PHRASE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("nasi goreng", "fried rice"),
    ("nasi putih", "white rice"),
    ("nasi merah", "red rice"),
    ("nasi uduk", "coconut rice (nasi uduk)"),
    ("nasi kuning", "turmeric rice (nasi kuning)"),
    ("dada ayam", "chicken breast"),
    ("paha ayam", "chicken thigh"),
    ("ayam goreng", "fried chicken"),
    ("ayam bakar", "grilled chicken"),
    ("ayam panggang", "roasted chicken"),
    ("ayam rebus", "boiled chicken"),
    ("ayam suwir", "shredded chicken"),
    ("telur rebus", "boiled egg"),
    ("telur dadar", "omelette"),
    ("telur ceplok", "fried egg"),
    ("telur mata sapi", "sunny-side up egg"),
    ("telur orak-arik", "scrambled egg"),
    ("tahu goreng", "fried tofu"),
    ("tahu kukus", "steamed tofu"),
    ("tahu putih", "white tofu"),
    ("tempe goreng", "fried tempeh"),
    ("tempe kukus", "steamed tempeh"),
    ("tempe bacem", "sweet braised tempeh"),
    ("susu kedelai", "soy milk"),
    ("susu almond", "almond milk"),
    ("susu cokelat", "chocolate milk"),
    ("susu coklat", "chocolate milk"),
    ("susu rendah lemak", "low-fat milk"),
    ("susu full cream", "full-cream milk"),
    ("roti tawar gandum", "whole wheat bread"),
    ("roti tawar", "white bread"),
    ("roti gandum", "whole wheat bread"),
    ("minyak goreng", "cooking oil"),
    ("minyak zaitun", "olive oil"),
    ("kecap manis", "sweet soy sauce"),
    ("kecap asin", "soy sauce"),
    ("saus sambal", "chili sauce"),
    ("saus tomat", "tomato ketchup"),
    ("air mineral", "mineral water"),
    ("teh tawar", "unsweetened tea"),
    ("teh manis", "sweetened tea"),
    ("teh hijau", "green tea"),
    ("kopi hitam", "black coffee"),
    ("kopi susu", "milk coffee"),
    ("tanpa gula", "unsweetened"),
    ("rendah lemak", "low-fat"),
    ("tanpa lemak", "fat-free"),
    ("tanpa kulit", "skinless"),
    ("dengan kulit", "with skin"),
    ("daging sapi", "beef"),
    ("ikan salmon", "salmon"),
    ("ikan tuna", "tuna"),
    ("ikan kembung", "mackerel"),
    ("ikan lele", "catfish"),
    ("ikan nila", "tilapia"),
    ("ubi jalar", "sweet potato"),
    ("kacang panjang", "yardlong beans"),
    ("kacang hijau", "mung beans"),
    ("kacang merah", "red kidney beans"),
    ("kacang tanah", "peanuts"),
    ("kacang almond", "almonds"),
    ("mie goreng", "fried noodles"),
    ("mi goreng", "fried noodles"),
    ("mie rebus", "boiled noodles"),
    ("mi rebus", "boiled noodles"),
    ("sayur bayam", "spinach soup"),
    ("sayur sop", "vegetable soup"),
    ("sayur asem", "tamarind vegetable soup"),
)

WORD_REPLACEMENTS: dict[str, str] = {
    "nasi": "rice",
    "ayam": "chicken",
    "daging": "meat",
    "sapi": "beef",
    "ikan": "fish",
    "udang": "shrimp",
    "cumi": "squid",
    "telur": "egg",
    "tahu": "tofu",
    "tempe": "tempeh",
    "susu": "milk",
    "keju": "cheese",
    "roti": "bread",
    "kentang": "potato",
    "singkong": "cassava",
    "jagung": "corn",
    "bayam": "spinach",
    "brokoli": "broccoli",
    "wortel": "carrot",
    "tomat": "tomato",
    "timun": "cucumber",
    "mentimun": "cucumber",
    "buncis": "green beans",
    "kangkung": "water spinach",
    "terong": "eggplant",
    "jamur": "mushroom",
    "selada": "lettuce",
    "kubis": "cabbage",
    "pisang": "banana",
    "apel": "apple",
    "alpukat": "avocado",
    "jeruk": "orange",
    "mangga": "mango",
    "pepaya": "papaya",
    "semangka": "watermelon",
    "nanas": "pineapple",
    "stroberi": "strawberry",
    "anggur": "grapes",
    "goreng": "fried",
    "rebus": "boiled",
    "kukus": "steamed",
    "panggang": "roasted",
    "bakar": "grilled",
    "tumis": "stir-fried",
    "segar": "fresh",
    "mentah": "raw",
    "matang": "cooked",
    "kering": "dry",
    "manis": "sweet",
    "pedas": "spicy",
    "tawar": "plain",
    "rasa": "flavor",
    "cokelat": "chocolate",
    "coklat": "chocolate",
    "vanila": "vanilla",
    "stroberi": "strawberry",
    "kerupuk": "crackers",
    "keripik": "chips",
    "biskuit": "biscuits",
    "sereal": "cereal",
    "kacang": "nuts",
    "sayur": "vegetable",
    "sayuran": "vegetables",
    "buah": "fruit",
    "jus": "juice",
    "teh": "tea",
    "kopi": "coffee",
    "madu": "honey",
    "gula": "sugar",
    "garam": "salt",
    "minyak": "oil",
    "mentega": "butter",
    "saus": "sauce",
    "kuah": "broth",
    "sup": "soup",
    "bubur": "porridge",
}


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9\s]", " ", (text or "").casefold()).split())


@lru_cache(maxsize=1)
def _norm_name_to_en() -> dict[str, str]:
    mapping: dict[str, str] = {}
    csv_path = ROOT / "db/foods.csv"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                fid = (row.get("id") or "").strip()
                name = (row.get("name") or "").strip()
                if fid in FOOD_EN_BY_ID and name:
                    mapping[_norm(name)] = FOOD_EN_BY_ID[fid]
    return mapping


def translate_food_name_en(name: str, fid: str | None = None) -> str:
    """Return a natural English display name for a food item."""
    if fid and fid in FOOD_EN_BY_ID:
        return FOOD_EN_BY_ID[fid]
    raw = (name or "").strip()
    if not raw:
        return raw
    exact = _norm_name_to_en().get(_norm(raw))
    if exact:
        return exact

    out = raw
    # Apply multi-word culinary phrase replacements first (case-insensitive)
    for src, dst in PHRASE_REPLACEMENTS:
        out = re.sub(rf"(?i)\b{re.escape(src)}\b", dst, out)

    # Apply single-word culinary replacements for remaining Indonesian food words
    def _replace_word(match: re.Match) -> str:
        w = match.group(0)
        repl = WORD_REPLACEMENTS.get(w.casefold())
        if not repl:
            return w
        return repl.capitalize() if w[0].isupper() else repl

    out = re.sub(r"[A-Za-z]+", _replace_word, out)
    if out and out[0].islower():
        out = out[0].upper() + out[1:]
    return out


def localize_food(food: dict | None, lang: str = "id") -> dict | None:
    if not food or lang != "en":
        return food
    out = dict(food)
    out["name"] = translate_food_name_en(str(food.get("name") or ""), food.get("id"))
    return out


def localize_item_name(item: dict, lang: str = "id") -> dict:
    if lang != "en" or not isinstance(item, dict):
        return item
    out = dict(item)
    fid = out.get("food_id")
    if out.get("item_name"):
        out["item_name"] = translate_food_name_en(str(out["item_name"]), fid)
    if out.get("food_name"):
        out["food_name"] = translate_food_name_en(str(out["food_name"]), fid)
    if out.get("cooking_method"):
        out["cooking_method"] = translate_food_name_en(str(out["cooking_method"]))
    return out


def food_search_score(food: dict, query: str, lang: str = "id") -> tuple[int, str] | None:
    """Bilingual search match against both Indonesian and English food names."""
    q = (query or "").strip().casefold()
    id_name = str(food.get("name") or "")
    en_name = translate_food_name_en(id_name, food.get("id"))
    display = en_name if lang == "en" else id_name
    if not q:
        return (2, display.casefold())

    id_low = id_name.casefold()
    en_low = en_name.casefold()
    disp_low = display.casefold()

    if disp_low == q or id_low == q or en_low == q:
        return (0, disp_low)
    if disp_low.startswith(q) or id_low.startswith(q) or en_low.startswith(q):
        return (1, disp_low)
    if q in disp_low or q in id_low or q in en_low:
        return (2, disp_low)

    tokens = [t for t in q.split() if t]
    if len(tokens) > 1:
        combined = f"{id_low} {en_low}"
        if all(t in combined for t in tokens):
            return (3, disp_low)
    return None
