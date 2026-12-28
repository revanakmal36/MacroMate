"""Shared global food catalog with strict semantic + nutritional deduplication."""
import re
from collections import defaultdict

SOURCE_PRIORITY = {
    "tkpi_kemenkes": 100,
    "usda": 95,
    "myfcd": 85,
    "openfoodfacts": 78,
    "community_catalog": 65,
    "user_custom": 60,
    "tkpi_estimate": 50,
    "ai_estimate": 20,
}

# Bilingual synonym map so slightly different Indonesian/English names for the same base ingredient collapse cleanly.
_CANON_SYNONYMS = {
    # Proteins
    "chicken": "ayam", "daging": "", "meat": "", "poultry": "ayam",
    "breast": "dada", "thigh": "paha", "drumstick": "paha", "wing": "sayap",
    "beef": "sapi", "steak": "sapi", "fish": "ikan", "salmon": "salmon", "tuna": "tuna",
    "shrimp": "udang", "prawn": "udang", "squid": "cumi", "calamari": "cumi",
    "egg": "telur", "eggs": "telur", "whole": "", "utuh": "",
    "tofu": "tahu", "tempeh": "tempe", "duck": "bebek", "catfish": "lele", "tilapia": "nila",
    # Carbs & staples
    "rice": "nasi", "white": "putih", "brown": "merah", "red": "merah",
    "noodle": "mie", "noodles": "mie", "mi": "mie", "bread": "roti", "toast": "roti",
    "potato": "kentang", "potatoes": "kentang", "sweet": "manis", "corn": "jagung",
    "oat": "oats", "oatmeal": "oats", "porridge": "bubur", "congee": "bubur",
    # Veggies & fruits
    "spinach": "bayam", "kangkong": "kangkung", "broccoli": "brokoli", "carrot": "wortel",
    "carrots": "wortel", "cabbage": "kol", "kubis": "kol", "tomato": "tomat", "tomatoes": "tomat",
    "cucumber": "timun", "ketimun": "timun", "lettuce": "selada", "bean": "kacang", "beans": "kacang",
    "sprout": "tauge", "sprouts": "tauge", "toge": "tauge", "buncis": "buncis",
    "banana": "pisang", "apple": "apel", "avocado": "alpukat", "papaya": "pepaya",
    "mango": "mangga", "orange": "jeruk", "watermelon": "semangka", "melon": "melon",
    "strawberry": "stroberi", "strawberries": "stroberi", "onion": "bawang", "shallot": "bawang", "shallots": "bawang", "garlic": "bawang",
    # Cooking methods
    "fried": "goreng", "deepfried": "goreng", "panfried": "goreng",
    "boiled": "rebus", "steamed": "kukus", "poached": "rebus",
    "grilled": "panggang", "roasted": "panggang", "baked": "panggang", "bakar": "panggang",
    "sauteed": "tumis", "stirfried": "tumis", "stir": "tumis", "oseng": "tumis", "cah": "tumis",
    "scrambled": "orakarik", "omelette": "dadar", "omelet": "dadar", "ceplok": "goreng",
    # Dairy & condiments
    "milk": "susu", "cheese": "keju", "yogurt": "yoghurt", "butter": "mentega",
    "oil": "minyak", "sauce": "saus", "chili": "sambal", "chilli": "sambal", "cracker": "kerupuk", "crackers": "kerupuk",
}

_STOPWORDS = {
    "dan", "dengan", "tanpa", "yang", "di", "ke", "dari", "untuk", "ala", "khas", "bumbu",
    "matang", "mentah", "segar", "biasa", "polos", "tawar", "utuh", "potong", "iris", "suwir",
    "porsi", "buah", "butir", "lembar", "sendok", "mangkuk", "piring", "gelas", "masakan",
    "and", "with", "without", "no", "in", "of", "the", "a", "an", "plain", "fresh", "cooked",
    "raw", "skinless", "boneless", "style", "homemade", "dish", "food", "serving", "slice", "slices",
    "only", "prepared", "regular", "original",
}


def normalize_food_name(name: str) -> str:
    """Normalize a food name for basic duplicate detection."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (name or "").casefold())
    return " ".join(cleaned.split())


def canonical_tokens(name: str) -> set[str]:
    """Extract canonical ingredient tokens (bilingual-normalized, stopword-stripped)."""
    raw = re.sub(r"[^a-z0-9\s]", " ", (name or "").casefold()).split()
    out = set()
    for tok in raw:
        if len(tok) < 2 or tok in _STOPWORDS:
            continue
        mapped = _CANON_SYNONYMS.get(tok, tok)
        if mapped and mapped not in _STOPWORDS:
            out.add(mapped)
    return out


def canonical_key(name: str) -> str:
    """Order-independent canonical ingredient key."""
    toks = sorted(canonical_tokens(name))
    return " ".join(toks) if toks else normalize_food_name(name)


def _nutrition_similar(a: dict, b: dict) -> bool:
    """Check whether two foods have closely matching nutrition per 100 g."""
    cal_a, cal_b = float(a.get("calories") or 0.0), float(b.get("calories") or 0.0)
    cal_tol = max(35.0, 0.22 * max(cal_a, cal_b))
    if abs(cal_a - cal_b) > cal_tol:
        return False
    for k in ("carbs_g", "protein_g", "fat_g"):
        va, vb = float(a.get(k) or 0.0), float(b.get(k) or 0.0)
        if abs(va - vb) > max(6.0, 0.30 * max(va, vb)):
            return False
    return True


def is_strict_duplicate(name_a: str, nut_a: dict | None, name_b: str, nut_b: dict | None) -> bool:
    """
    Strict semantic + nutritional duplicate test:
    Returns True if two items represent the same ingredient/dish even when named slightly differently.
    """
    na, nb = normalize_food_name(name_a), normalize_food_name(name_b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    ka, kb = canonical_key(name_a), canonical_key(name_b)
    if ka and ka == kb:
        return True
    ta, tb = canonical_tokens(name_a), canonical_tokens(name_b)
    if not ta or not tb:
        return False
    inter = ta & tb
    if not inter:
        return False
    jaccard = len(inter) / len(ta | tb)
    if jaccard >= 0.72:
        return True
    # Slightly different naming (e.g. extra descriptor) but same core ingredient + very similar nutrition
    subset_ratio = len(inter) / min(len(ta), len(tb))
    if subset_ratio >= 0.85 and jaccard >= 0.55 and nut_a and nut_b and _nutrition_similar(nut_a, nut_b):
        return True
    return False


def validate_nutrition_plausibility(
    calories: float, carbs_g: float, protein_g: float, fat_g: float, fiber_g: float | None = None
) -> None:
    """Reject physically impossible nutrition values per 100 g."""
    macro_sum = carbs_g + protein_g + fat_g
    if macro_sum > 105.0:
        raise ValueError(
            "Total karbohidrat + protein + lemak per 100 g tidak boleh melebihi 100 g. Periksa kembali label gizi."
        )
    if fiber_g is not None and fiber_g > 100.0:
        raise ValueError("Nilai serat per 100 g tidak valid.")
    expected = 4.0 * carbs_g + 4.0 * protein_g + 9.0 * fat_g
    if calories > 60.0 and expected == 0.0:
        raise ValueError("Nilai makronutrien (karbo, protein, lemak) tidak boleh semuanya 0 jika kalori > 60 kkal.")
    if expected > 0.0 and abs(calories - expected) > max(120.0, 0.45 * expected):
        raise ValueError(
            f"Kalori ({round(calories)} kkal) tidak konsisten dengan makronutrien "
            f"(perkiraan Atwater ~{round(expected)} kkal). Periksa kembali angka per 100 g."
        )


def validity_score(row: dict) -> tuple[float, int, str]:
    """Compute a deterministic nutrition validity score; higher is more authoritative/valid."""
    score = float(SOURCE_PRIORITY.get(row.get("source", ""), 40))

    cal = float(row.get("calories") or 0.0)
    carbs = float(row.get("carbs_g") or 0.0)
    prot = float(row.get("protein_g") or 0.0)
    fat = float(row.get("fat_g") or 0.0)
    fiber = row.get("fiber_g")

    macro_sum = carbs + prot + fat
    if macro_sum <= 102.0:
        score += 15.0
    else:
        score -= 30.0

    if fiber is not None:
        score += 15.0

    expected = 4.0 * carbs + 4.0 * prot + 9.0 * fat
    if cal > 50.0 and expected == 0.0:
        score -= 25.0
    elif expected > 0.0:
        diff = abs(cal - expected)
        if diff <= max(25.0, 0.15 * expected):
            score += 20.0
        elif diff <= max(60.0, 0.30 * expected):
            score += 10.0
        elif diff > max(150.0, 0.50 * expected):
            score -= 25.0

    is_global = 1 if row.get("created_by_user_id") is None else 0
    return (score, is_global, str(row.get("id", "")))


def find_existing_food(c, name: str, alt_name: str = "", nutrition: dict | None = None) -> dict | None:
    """Strictly search the shared global catalog for an exact or semantic/near-duplicate match."""
    rows = c.all("SELECT * FROM foods WHERE created_by_user_id IS NULL")
    matches = []
    for r in rows:
        if is_strict_duplicate(name, nutrition, r["name"], r):
            matches.append(r)
        elif alt_name and is_strict_duplicate(alt_name, nutrition, r["name"], r):
            matches.append(r)
    if not matches:
        return None
    matches.sort(key=validity_score, reverse=True)
    return matches[0]


def find_user_ai_estimate(c, user_id: str, name: str) -> dict | None:
    """Legacy wrapper — now checks shared global catalog strictly."""
    return find_existing_food(c, name)


def deduplicate_foods(c) -> dict:
    """
    Strict global catalog deduplication:
    1. Promote all catalog items (including legacy ai_estimate) to shared global catalog (created_by_user_id = NULL)
       and upgrade legacy 'ai_estimate' labels to 'community_catalog'.
    2. Merge exact and strict near-duplicate names (e.g. slight wording variants for the same ingredient),
       keeping only the single highest-authority official entry (TKPI > USDA > MyFCD > OFF > Community).
    3. Redirect all meal_log_items references to the winning entry and delete duplicates.
    """
    c.run("UPDATE foods SET source='community_catalog' WHERE source='ai_estimate'")
    c.run("UPDATE foods SET created_by_user_id=NULL WHERE created_by_user_id IS NOT NULL")

    rows = c.all("SELECT * FROM foods")
    # Sort highest-authority first so official sources always become cluster winners
    rows.sort(key=validity_score, reverse=True)

    clusters: list[tuple[dict, list[dict]]] = []
    for row in rows:
        placed = False
        for winner, members in clusters:
            if is_strict_duplicate(row["name"], row, winner["name"], winner):
                members.append(row)
                placed = True
                break
        if not placed:
            clusters.append((row, [row]))

    removed = 0
    merged_groups = 0
    for winner, members in clusters:
        if len(members) <= 1:
            continue
        merged_groups += 1
        for loser in members[1:]:
            c.run("UPDATE meal_log_items SET food_id=? WHERE food_id=?", (winner["id"], loser["id"]))
            c.run("DELETE FROM user_hidden_foods WHERE food_id=?", (loser["id"],))
            c.run("DELETE FROM foods WHERE id=?", (loser["id"],))
            removed += 1

    return {"merged_groups": merged_groups, "removed_duplicates": removed}
