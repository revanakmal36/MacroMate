"""Bilingual (Indonesian <-> English) food catalog translation and search helpers."""
import csv
import re
from functools import lru_cache
from .db import ROOT

# Exact English display names for all 134 seeded foods in db/foods.csv (TKPI Kemenkes, USDA, MyFCD).
FOOD_EN_BY_ID: dict[str, str] = {
    "AP001": "White rice, cooked",
    "AP002": "Soft steamed rice (nasi tim)",
    "AP005": "Red rice, cooked",
    "AP010": "Young corn, boiled",
    "AP012": "Yellow corn kernels, boiled",
    "AP015": "Black glutinous rice, cooked",
    "AP017": "White glutinous rice, cooked",
    "CP060": "Soy milk",
    "CP061": "Raw tofu",
    "CP062": "Fried tofu",
    "CP063": "Egg tofu",
    "CP076": "Fried tempeh",
    "CP077": "Raw soybean tempeh",
    "173944": "Fresh banana",
    "173424": "Boiled egg",
    "171477": "Roasted skinless chicken breast",
    "171413": "Olive oil",
    "DR008": "Fresh spinach",
    "DR009": "Fresh red spinach",
    "DR010": "Fresh beetroot",
    "DR013": "Fresh green beans",
    "DR016": "Fresh choy sum",
    "167762": "Fresh strawberries",
    "167765": "Fresh watermelon",
    "169097": "Fresh sweet orange",
    "169124": "Fresh pineapple",
    "169705": "Whole oats, dry",
    "169910": "Fresh mango",
    "169926": "Fresh papaya",
    "170894": "Plain nonfat Greek yogurt",
    "171075": "Roasted chicken breast with skin",
    "171474": "Raw chicken breast with skin",
    "171688": "Fresh apple with skin",
    "171705": "Fresh avocado",
    "171796": "Raw ground beef, 15% fat",
    "172373": "Raw chicken drumstick with skin",
    "172376": "Roasted skinless chicken drumstick",
    "172385": "Raw chicken thigh with skin",
    "172388": "Roasted skinless chicken thigh",
    "172470": "Smooth unsalted peanut butter",
    "173044": "Fresh guava",
    "173612": "Roasted chicken drumstick with skin",
    "173614": "Raw skinless chicken drumstick",
    "173625": "Roasted chicken thigh with skin",
    "173627": "Raw skinless chicken thigh",
    "174030": "Raw ground beef, 10% fat",
    "174216": "Raw blue mussels",
    "174223": "Raw squid",
    "174266": "Smooth salted peanut butter",
    "175168": "Cooked Atlantic salmon (dry heat)",
    "175176": "Raw tilapia",
    "175177": "Cooked tilapia (dry heat)",
    "171077": "Raw boneless skinless chicken breast",
    "175179": "Raw shrimp",
    "175180": "Cooked shrimp",
    "173905": "Cooked oatmeal with water, unsalted",
    "171287": "Whole chicken egg (plain, no oil)",
    "167755": "Fresh raspberries",
    "171711": "Fresh blueberries",
    "173946": "Fresh blackberries",
    "171284": "Plain whole-milk yogurt",
    "171016": "Sesame oil",
    "174529": "Oyster sauce",
    "174277": "Soy sauce (shoyu)",
    "168556": "Tomato ketchup",
    "172234": "Yellow mustard",
    "173469": "Apple cider vinegar",
    "BP045": "Fried shrimp crackers (kerupuk udang)",
    "BP042": "Fried fish crackers (kerupuk kemplang)",
    "BP044": "Fried noodle crackers (kerupuk mie)",
    "MY221010": "Fried wheat noodles (mie goreng)",
    "EST-BP044": "Fried crackers (kerupuk, estimate)",
    "DR034": "Fresh water spinach",
    "DR035": "Stir-fried water spinach",
    "DR066": "Fresh napa cabbage",
    "DR065": "Fresh mustard greens",
    "170390": "Fresh bok choy",
    "DR024": "Boiled cassava leaves",
    "DR022": "Fresh papaya leaves",
    "DR019": "Fresh katuk leaves",
    "DR020": "Fresh moringa leaves",
    "DR069": "Fresh green lettuce",
    "DR070": "Fresh celery",
    "DR038": "Fresh lemon basil",
    "DR029": "Fresh yellow velvetleaf (genjer)",
    "DR042": "Fresh white cabbage",
    "169977": "Fresh red cabbage",
    "DR005": "Boiled spinach",
    "170379": "Fresh broccoli",
    "170380": "Steamed / boiled broccoli",
    "169986": "Fresh cauliflower",
    "DR078": "Fresh carrots",
    "170394": "Boiled carrots",
    "DR033": "Fresh yardlong beans",
    "DR014": "Boiled green beans",
    "DR074": "Fresh purple eggplant",
    "DR046": "Fresh chayote squash",
    "DR045": "Fresh pumpkin",
    "DR050": "Fresh cucumber",
    "DR075": "Fresh red tomato",
    "DR057": "Fresh bitter melon",
    "DR055": "Fresh luffa gourd",
    "170108": "Fresh red bell pepper",
    "170427": "Fresh green bell pepper",
    "169260": "Fresh okra",
    "DR032": "Fresh baby corn",
    "168389": "Fresh asparagus",
    "DR052": "Fresh young jackfruit",
    "DR072": "Fresh mung bean sprouts",
    "DR073": "Fresh soybean sprouts",
    "DR060": "Fresh bamboo shoots",
    "DR048": "Fresh white radish (daikon)",
    "DR031": "Fresh oyster mushrooms",
    "DR030": "Fresh wood ear mushrooms",
    "169251": "Fresh button mushrooms",
    "168411": "Boiled edamame",
    "DR058": "Fresh stink beans (petai)",
    "BP010": "Boiled potatoes",
    "BP021": "Boiled yellow sweet potato",
    "BP023": "Steamed purple sweet potato",
    "BP016": "Boiled cassava",
    "DR101": "Sayur asem (tamarind vegetable soup)",
    "DR102": "Clear vegetable soup (sayur sop)",
    "DR103": "Capcay (stir-fried mixed vegetables)",
    "DR104": "Gado-gado (steamed vegetables with peanut sauce)",
    "DR105": "Stir-fried green beans & carrots",
    "EP015": "Fresh mackerel",
    "EP016": "Grilled mackerel",
    "EP028": "Fresh mackerel tuna",
    "EP018": "Fried catfish",
    "CP078": "Steamed tempeh",
    "CP064": "Steamed tofu",
    "FP005": "Omelette",
    "FP006": "Sunny-side up fried egg",
}

# Signature Indonesian dishes / condiments to keep authentic (not literally word-for-word mangled).
SIGNATURE_ID_DISHES = (
    "sambal", "rendang", "rawon", "soto", "bakso", "pempek", "gudeg", "pecel", "gado-gado", "gado gado",
    "ketoprak", "martabak", "siomay", "batagor", "otak-otak", "pepes", "semur", "balado", "rica-rica",
    "woku", "geprek", "penyet", "bacem", "opor", "gulai", "tongseng", "sate", "empal", "serundeng",
    "abon", "lontong", "ketupat", "bubur ayam", "nasi uduk", "nasi kuning", "nasi liwet", "nasi padang",
    "sayur asem", "sayur lodeh", "capcay", "seblak", "cireng", "cilok", "cimol", "lemper", "klepon",
    "onde-onde", "kerak telor", "tempe mendoan", "mie aceh", "mie kocok", "tekwan", "kupat tahu",
    "tahu tek", "coto", "konro", "papeda", "emping",
)

# Exact normalized-name overrides for popular barcode & common AI-scanned Indonesian items.
EXACT_NAME_EN: dict[str, str] = {
    "bawang goreng": "Fried shallots",
    "bawang merah goreng": "Fried shallots",
    "bawang putih goreng": "Fried garlic",
    "bawang bombay goreng": "Fried onion",
    "daging ayam": "Chicken meat",
    "daging sapi": "Beef",
    "daging kambing": "Lamb",
    "daging bebek": "Duck meat",
    "kol": "Cabbage",
    "kubis": "Cabbage",
    "ultra milk cokelat": "Ultra Milk Chocolate",
    "bear brand susu steril": "Bear Brand Sterilized Milk",
    "yakult minuman susu fermentasi": "Yakult Fermented Milk Drink",
    "teh pucuk harum melati": "Teh Pucuk Harum Jasmine Tea",
    "pocari sweat minuman isotonik": "Pocari Sweat Isotonic Drink",
    "hydro coco air kelapa asli": "Hydro Coco Pure Coconut Water",
    "indomie mi goreng original kering": "Indomie Mi Goreng Original (dry)",
    "indomie rasa soto mie kering": "Indomie Soto Mie Flavor (dry)",
    "indomie rasa ayam bawang kering": "Indomie Chicken Onion Flavor (dry)",
    "kanzler singles sosis original": "Kanzler Singles Original Sausage",
    "sari roti tawar kupas": "Sari Roti Crustless White Bread",
    "le minerale air mineral": "Le Minerale Mineral Water",
    "aqua air mineral": "Aqua Mineral Water",
    "energen cokelat sereal kering": "Energen Chocolate Cereal (dry)",
    "quaker instant oatmeal kering": "Quaker Instant Oatmeal (dry)",
}

# Multi-word culinary phrases (longest-first so compound terms translate naturally).
PHRASE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("bawang merah goreng", "fried shallots"),
    ("bawang putih goreng", "fried garlic"),
    ("bawang bombay goreng", "fried onion"),
    ("bawang goreng", "fried shallots"),
    ("bawang merah", "shallots"),
    ("bawang putih", "garlic"),
    ("bawang bombay", "onion"),
    ("daun bawang", "scallions"),
    ("roti tawar gandum", "whole wheat bread"),
    ("roti tawar kupas", "crustless white bread"),
    ("roti tawar", "white bread"),
    ("roti gandum", "whole wheat bread"),
    ("susu rendah lemak", "low-fat milk"),
    ("susu full cream", "full-cream milk"),
    ("susu kedelai", "soy milk"),
    ("susu almond", "almond milk"),
    ("susu cokelat", "chocolate milk"),
    ("susu coklat", "chocolate milk"),
    ("susu steril", "sterilized milk"),
    ("minuman susu fermentasi", "fermented milk drink"),
    ("minuman isotonik", "isotonic drink"),
    ("air kelapa asli", "pure coconut water"),
    ("air kelapa", "coconut water"),
    ("air mineral", "mineral water"),
    ("nasi goreng", "fried rice"),
    ("nasi putih", "white rice"),
    ("nasi merah", "red rice"),
    ("dada ayam", "chicken breast"),
    ("paha ayam", "chicken thigh"),
    ("sayap ayam", "chicken wing"),
    ("daging ayam", "chicken"),
    ("daging sapi", "beef"),
    ("daging kambing", "lamb"),
    ("daging bebek", "duck"),
    ("daging ikan", "fish fillet"),
    ("ayam goreng", "fried chicken"),
    ("ayam bakar", "grilled chicken"),
    ("ayam panggang", "roasted chicken"),
    ("ayam rebus", "boiled chicken"),
    ("ayam kukus", "steamed chicken"),
    ("ayam suwir", "shredded chicken"),
    ("ayam kecap", "soy-braised chicken"),
    ("telur mata sapi", "sunny-side up fried egg"),
    ("telur orak-arik", "scrambled eggs"),
    ("telur rebus", "boiled egg"),
    ("telur dadar", "omelette"),
    ("telur ceplok", "fried egg"),
    ("telur asin", "salted egg"),
    ("telur puyuh", "quail egg"),
    ("tahu goreng", "fried tofu"),
    ("tahu kukus", "steamed tofu"),
    ("tahu putih", "white tofu"),
    ("tahu kuning", "yellow tofu"),
    ("tahu sutra", "silken tofu"),
    ("tahu isi", "stuffed fried tofu"),
    ("tempe goreng", "fried tempeh"),
    ("tempe kukus", "steamed tempeh"),
    ("tempe orek", "sweet soy stir-fried tempeh"),
    ("ikan goreng", "fried fish"),
    ("ikan bakar", "grilled fish"),
    ("ikan kukus", "steamed fish"),
    ("ikan salmon", "salmon"),
    ("ikan tuna", "tuna"),
    ("ikan kembung", "mackerel"),
    ("ikan lele", "catfish"),
    ("ikan nila", "tilapia"),
    ("ikan tongkol", "mackerel tuna"),
    ("ikan teri", "anchovies"),
    ("udang goreng", "fried shrimp"),
    ("udang rebus", "boiled shrimp"),
    ("cumi goreng", "fried squid"),
    ("kentang goreng", "french fries"),
    ("kentang rebus", "boiled potato"),
    ("kentang tumbuk", "mashed potato"),
    ("pisang goreng", "fried banana"),
    ("pisang rebus", "boiled banana"),
    ("singkong goreng", "fried cassava"),
    ("singkong rebus", "boiled cassava"),
    ("ubi jalar", "sweet potato"),
    ("ubi goreng", "fried sweet potato"),
    ("ubi rebus", "boiled sweet potato"),
    ("ubi bakar", "roasted sweet potato"),
    ("tumis kangkung", "stir-fried water spinach"),
    ("tumis buncis", "stir-fried green beans"),
    ("tumis tauge", "stir-fried bean sprouts"),
    ("tumis toge", "stir-fried bean sprouts"),
    ("tumis brokoli", "stir-fried broccoli"),
    ("tumis bayam", "stir-fried spinach"),
    ("tumis sawi", "stir-fried mustard greens"),
    ("tumis jamur", "stir-fried mushrooms"),
    ("cah kangkung", "stir-fried water spinach"),
    ("cah brokoli", "stir-fried broccoli"),
    ("sayur bayam", "spinach soup"),
    ("sayur sop", "vegetable soup"),
    ("kacang panjang", "yardlong beans"),
    ("kacang hijau", "mung beans"),
    ("kacang merah", "red kidney beans"),
    ("kacang tanah", "peanuts"),
    ("kacang almond", "almonds"),
    ("kacang mete", "cashews"),
    ("mie goreng", "fried noodles"),
    ("mi goreng", "fried noodles"),
    ("mie rebus", "boiled noodles"),
    ("mi rebus", "boiled noodles"),
    ("bihun goreng", "fried rice vermicelli"),
    ("kwetiau goreng", "fried flat rice noodles"),
    ("minyak goreng", "cooking oil"),
    ("minyak zaitun", "olive oil"),
    ("kecap manis", "sweet soy sauce"),
    ("kecap asin", "soy sauce"),
    ("saus sambal", "chili sauce"),
    ("saus tomat", "tomato ketchup"),
    ("saus tiram", "oyster sauce"),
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
    ("perkedel kentang", "potato fritter"),
)

# Indonesian trailing modifiers that belong BEFORE the noun in natural English.
TRAILING_MODIFIERS: tuple[tuple[str, str], ...] = (
    ("goreng", "Fried"),
    ("rebus", "Boiled"),
    ("kukus", "Steamed"),
    ("panggang", "Roasted"),
    ("bakar", "Grilled"),
    ("tumis", "Stir-fried"),
    ("segar", "Fresh"),
    ("mentah", "Raw"),
    ("matang", "Cooked"),
    ("kering", "Dry"),
    ("renyah", "Crispy"),
)

WORD_REPLACEMENTS: dict[str, str] = {
    "nasi": "rice",
    "ayam": "chicken",
    "daging": "meat",
    "sapi": "beef",
    "kambing": "lamb",
    "bebek": "duck",
    "ikan": "fish",
    "udang": "shrimp",
    "cumi": "squid",
    "kerang": "clams",
    "kepiting": "crab",
    "teri": "anchovies",
    "tongkol": "mackerel tuna",
    "lele": "catfish",
    "nila": "tilapia",
    "kembung": "mackerel",
    "gurame": "gourami",
    "patin": "pangasius",
    "bandeng": "milkfish",
    "kakap": "snapper",
    "bawal": "pomfret",
    "telur": "egg",
    "tahu": "tofu",
    "tempe": "tempeh",
    "sosis": "sausage",
    "kornet": "corned beef",
    "hati": "liver",
    "ampela": "gizzard",
    "ceker": "chicken feet",
    "susu": "milk",
    "keju": "cheese",
    "roti": "bread",
    "kentang": "potato",
    "singkong": "cassava",
    "ubi": "sweet potato",
    "talas": "taro",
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
    "kol": "cabbage",
    "sawi": "mustard greens",
    "tauge": "bean sprouts",
    "toge": "bean sprouts",
    "labu": "squash",
    "pare": "bitter melon",
    "oyong": "luffa",
    "rebung": "bamboo shoots",
    "seledri": "celery",
    "kemangi": "lemon basil",
    "bawang": "onion",
    "cabai": "chili",
    "cabe": "chili",
    "jahe": "ginger",
    "kunyit": "turmeric",
    "serai": "lemongrass",
    "kelapa": "coconut",
    "santan": "coconut milk",
    "tepung": "flour",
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
    "jambu": "guava",
    "nangka": "jackfruit",
    "salak": "snake fruit",
    "belimbing": "starfruit",
    "sirsak": "soursop",
    "kurma": "dates",
    "kismis": "raisins",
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
    "kerupuk": "crackers",
    "keripik": "chips",
    "biskuit": "biscuits",
    "sereal": "cereal",
    "kacang": "peanuts",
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
    mapping: dict[str, str] = dict(EXACT_NAME_EN)
    csv_path = ROOT / "db/foods.csv"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                fid = (row.get("id") or "").strip()
                name = (row.get("name") or "").strip()
                if fid in FOOD_EN_BY_ID and name:
                    mapping[_norm(name)] = FOOD_EN_BY_ID[fid]
    return mapping


def _is_signature_indonesian(norm_text: str) -> bool:
    for dish in SIGNATURE_ID_DISHES:
        if re.search(rf"\b{re.escape(dish)}\b", norm_text):
            return True
    return False


def _translate_words(text: str) -> str:
    out = text
    for src, dst in PHRASE_REPLACEMENTS:
        out = re.sub(rf"(?i)\b{re.escape(src)}\b", dst, out)

    def _replace_word(match: re.Match) -> str:
        w = match.group(0)
        repl = WORD_REPLACEMENTS.get(w.casefold())
        if not repl:
            return w
        return repl

    out = re.sub(r"[A-Za-z]+", _replace_word, out)
    return " ".join(out.split())


def translate_food_name_en(name: str, fid: str | None = None) -> str:
    """Return a natural, grammatically accurate English display name (preserving authentic Indonesian signature dishes)."""
    if fid and fid in FOOD_EN_BY_ID:
        return FOOD_EN_BY_ID[fid]
    raw = (name or "").strip()
    if not raw:
        return raw
    norm = _norm(raw)
    exact = _norm_name_to_en().get(norm)
    if exact:
        return exact

    # Preserve authentic Indonesian signature dishes (e.g., Sambal bawang, Rendang, Soto ayam, Gado-gado)
    if _is_signature_indonesian(norm):
        return raw

    # Handle natural English adjective-before-noun ordering for simple "<Noun> <Method>" Indonesian names
    # (e.g. "Kol rebus" -> "Boiled cabbage", "Brokoli kukus" -> "Steamed broccoli")
    if "," not in raw and "(" not in raw:
        for id_mod, en_mod in TRAILING_MODIFIERS:
            m = re.fullmatch(rf"(.+?)\s+{id_mod}", raw, flags=re.IGNORECASE)
            if m:
                base_part = m.group(1).strip()
                # Check if the whole phrase already has an exact phrase translation first
                whole_phrase_hit = any(re.fullmatch(rf"(?i){re.escape(src)}", raw) for src, _ in PHRASE_REPLACEMENTS)
                if not whole_phrase_hit and base_part:
                    translated_base = _translate_words(base_part).lower()
                    return f"{en_mod} {translated_base}".strip()

    out = _translate_words(raw)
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
