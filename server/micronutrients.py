"""Micronutrient schema definitions, TKPI/USDA per-100g reference estimator, and daily aggregation."""

from __future__ import annotations

import re

MICRO_FIELDS: tuple[str, ...] = (
    "sugar_g",
    "sodium_mg",
    "magnesium_mg",
    "potassium_mg",
    "calcium_mg",
    "iron_mg",
    "vitamin_d_mcg",
    "vitamin_c_mg",
    "vitamin_b12_mcg",
)

# Per-100g micronutrient reference profiles grounded in TKPI Kemenkes & USDA FoodData Central.
# Keys: (keywords_tuple, per_100g_dict)
_REFERENCE_PROFILES: list[tuple[tuple[str, ...], dict[str, float]]] = [
    # Staples & carbs
    (("nasi putih", "white rice", "beras putih"), {
        "sugar_g": 0.1, "sodium_mg": 1.0, "magnesium_mg": 12.0, "potassium_mg": 35.0,
        "calcium_mg": 10.0, "iron_mg": 0.2, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.0,
    }),
    (("nasi merah", "brown rice", "beras merah"), {
        "sugar_g": 0.4, "sodium_mg": 5.0, "magnesium_mg": 43.0, "potassium_mg": 86.0,
        "calcium_mg": 10.0, "iron_mg": 0.5, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.0,
    }),
    (("oat", "havermut", "oatmeal"), {
        "sugar_g": 1.0, "sodium_mg": 2.0, "magnesium_mg": 138.0, "potassium_mg": 362.0,
        "calcium_mg": 52.0, "iron_mg": 4.2, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.0,
    }),
    (("kentang", "potato"), {
        "sugar_g": 0.9, "sodium_mg": 6.0, "magnesium_mg": 23.0, "potassium_mg": 421.0,
        "calcium_mg": 12.0, "iron_mg": 0.8, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 19.7, "vitamin_b12_mcg": 0.0,
    }),
    (("ubi", "sweet potato"), {
        "sugar_g": 4.2, "sodium_mg": 55.0, "magnesium_mg": 25.0, "potassium_mg": 337.0,
        "calcium_mg": 30.0, "iron_mg": 0.6, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 19.6, "vitamin_b12_mcg": 0.0,
    }),
    (("roti", "bread", "toast"), {
        "sugar_g": 5.0, "sodium_mg": 490.0, "magnesium_mg": 25.0, "potassium_mg": 115.0,
        "calcium_mg": 110.0, "iron_mg": 2.5, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.0,
    }),
    (("mi ", "mie", "indomie", "ramen", "noodle", "pasta", "bihun", "kwetiau"), {
        "sugar_g": 3.5, "sodium_mg": 780.0, "magnesium_mg": 28.0, "potassium_mg": 110.0,
        "calcium_mg": 22.0, "iron_mg": 1.8, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.0,
    }),
    (("kerupuk", "kemplang", "keripik", "chips", "crackers"), {
        "sugar_g": 2.0, "sodium_mg": 680.0, "magnesium_mg": 22.0, "potassium_mg": 140.0,
        "calcium_mg": 45.0, "iron_mg": 1.0, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.2,
    }),

    # Proteins (poultry, eggs, fish, beef, soy)
    (("fried chicken", "ayam goreng", "ayam krispi", "ayam tepung"), {
        "sugar_g": 0.5, "sodium_mg": 520.0, "magnesium_mg": 24.0, "potassium_mg": 250.0,
        "calcium_mg": 18.0, "iron_mg": 1.1, "vitamin_d_mcg": 0.2, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.4,
    }),
    (("ayam", "chicken", "dada ayam", "paha ayam"), {
        "sugar_g": 0.0, "sodium_mg": 140.0, "magnesium_mg": 27.0, "potassium_mg": 256.0,
        "calcium_mg": 15.0, "iron_mg": 1.0, "vitamin_d_mcg": 0.2, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.4,
    }),
    (("telur", "egg"), {
        "sugar_g": 0.4, "sodium_mg": 142.0, "magnesium_mg": 12.0, "potassium_mg": 138.0,
        "calcium_mg": 56.0, "iron_mg": 1.8, "vitamin_d_mcg": 2.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.9,
    }),
    (("salmon",), {
        "sugar_g": 0.0, "sodium_mg": 59.0, "magnesium_mg": 29.0, "potassium_mg": 363.0,
        "calcium_mg": 12.0, "iron_mg": 0.8, "vitamin_d_mcg": 11.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 3.2,
    }),
    (("tuna", "tongkol", "cakalang", "kembung", "sarden"), {
        "sugar_g": 0.0, "sodium_mg": 95.0, "magnesium_mg": 35.0, "potassium_mg": 320.0,
        "calcium_mg": 28.0, "iron_mg": 1.3, "vitamin_d_mcg": 4.5, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 2.5,
    }),
    (("ikan", "nila", "lele", "gurame", "patin", "bandeng", "fish", "udang", "shrimp", "cumi"), {
        "sugar_g": 0.0, "sodium_mg": 85.0, "magnesium_mg": 30.0, "potassium_mg": 300.0,
        "calcium_mg": 40.0, "iron_mg": 0.9, "vitamin_d_mcg": 2.8, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 1.8,
    }),
    (("sapi", "beef", "rendang", "bakso", "steak", "daging"), {
        "sugar_g": 0.2, "sodium_mg": 180.0, "magnesium_mg": 22.0, "potassium_mg": 318.0,
        "calcium_mg": 18.0, "iron_mg": 2.6, "vitamin_d_mcg": 0.1, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 2.4,
    }),
    (("tempe", "tempeh"), {
        "sugar_g": 0.5, "sodium_mg": 9.0, "magnesium_mg": 81.0, "potassium_mg": 412.0,
        "calcium_mg": 111.0, "iron_mg": 2.7, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.1,
    }),
    (("tahu", "tofu"), {
        "sugar_g": 0.6, "sodium_mg": 7.0, "magnesium_mg": 30.0, "potassium_mg": 121.0,
        "calcium_mg": 130.0, "iron_mg": 1.6, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.1, "vitamin_b12_mcg": 0.0,
    }),
    (("sosis", "nugget", "kornet", "ham"), {
        "sugar_g": 1.8, "sodium_mg": 820.0, "magnesium_mg": 16.0, "potassium_mg": 210.0,
        "calcium_mg": 22.0, "iron_mg": 1.2, "vitamin_d_mcg": 0.2, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.9,
    }),

    # Condiments & sauces
    (("sambal", "cabai", "chili", "saos", "saus"), {
        "sugar_g": 4.5, "sodium_mg": 760.0, "magnesium_mg": 18.0, "potassium_mg": 220.0,
        "calcium_mg": 18.0, "iron_mg": 0.8, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 42.0, "vitamin_b12_mcg": 0.0,
    }),
    (("kecap", "soy sauce"), {
        "sugar_g": 28.0, "sodium_mg": 2400.0, "magnesium_mg": 30.0, "potassium_mg": 210.0,
        "calcium_mg": 20.0, "iron_mg": 1.5, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.0,
    }),

    # Sweetened beverages & snacks
    (("nipis madu", "teh botol", "teh pucuk", "frestea", "floridina", "pocari", "soda", "cola", "sprite", "fanta", "boba", "es teh", "kopi susu", "jus", "sirup", "madu"), {
        "sugar_g": 8.5, "sodium_mg": 22.0, "magnesium_mg": 3.0, "potassium_mg": 25.0,
        "calcium_mg": 8.0, "iron_mg": 0.05, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 12.0, "vitamin_b12_mcg": 0.0,
    }),

    # Vegetables & fruits
    (("bayam", "spinach", "kangkung", "sawi", "pakcoy", "sayur"), {
        "sugar_g": 0.5, "sodium_mg": 65.0, "magnesium_mg": 72.0, "potassium_mg": 460.0,
        "calcium_mg": 95.0, "iron_mg": 2.5, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 28.0, "vitamin_b12_mcg": 0.0,
    }),
    (("brokoli", "broccoli", "buncis", "kacang panjang", "edamame"), {
        "sugar_g": 1.8, "sodium_mg": 28.0, "magnesium_mg": 32.0, "potassium_mg": 310.0,
        "calcium_mg": 47.0, "iron_mg": 1.0, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 55.0, "vitamin_b12_mcg": 0.0,
    }),
    (("wortel", "carrot", "tomat", "tomato", "timun", "selada", "salad"), {
        "sugar_g": 3.2, "sodium_mg": 24.0, "magnesium_mg": 12.0, "potassium_mg": 240.0,
        "calcium_mg": 18.0, "iron_mg": 0.4, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 14.0, "vitamin_b12_mcg": 0.0,
    }),
    (("alpukat", "avocado"), {
        "sugar_g": 0.7, "sodium_mg": 7.0, "magnesium_mg": 29.0, "potassium_mg": 485.0,
        "calcium_mg": 12.0, "iron_mg": 0.6, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 10.0, "vitamin_b12_mcg": 0.0,
    }),
    (("pisang", "banana"), {
        "sugar_g": 12.2, "sodium_mg": 1.0, "magnesium_mg": 27.0, "potassium_mg": 358.0,
        "calcium_mg": 5.0, "iron_mg": 0.3, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 8.7, "vitamin_b12_mcg": 0.0,
    }),
    (("jeruk", "orange", "nipis", "lemon", "mangga", "pepaya", "jambu", "stroberi", "apel", "buah"), {
        "sugar_g": 9.5, "sodium_mg": 2.0, "magnesium_mg": 11.0, "potassium_mg": 175.0,
        "calcium_mg": 28.0, "iron_mg": 0.2, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 42.0, "vitamin_b12_mcg": 0.0,
    }),

    # Dairy & nuts
    (("susu", "milk", "yogurt", "yoghurt", "cimory", "ultra milk", "yakult"), {
        "sugar_g": 5.5, "sodium_mg": 44.0, "magnesium_mg": 11.0, "potassium_mg": 150.0,
        "calcium_mg": 120.0, "iron_mg": 0.05, "vitamin_d_mcg": 1.1, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.45,
    }),
    (("keju", "cheese"), {
        "sugar_g": 1.0, "sodium_mg": 650.0, "magnesium_mg": 27.0, "potassium_mg": 98.0,
        "calcium_mg": 680.0, "iron_mg": 0.4, "vitamin_d_mcg": 0.6, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 1.1,
    }),
    (("kacang", "almond", "peanut", "mete", "cashew", "walnut"), {
        "sugar_g": 4.2, "sodium_mg": 120.0, "magnesium_mg": 175.0, "potassium_mg": 680.0,
        "calcium_mg": 80.0, "iron_mg": 3.5, "vitamin_d_mcg": 0.0, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.0,
    }),

    (("cokelat", "chocolate", "wafer", "biskuit", "oreo", "beng-beng", "kue", "cake", "donat", "martabak", "es krim"), {
        "sugar_g": 32.0, "sodium_mg": 190.0, "magnesium_mg": 38.0, "potassium_mg": 165.0,
        "calcium_mg": 65.0, "iron_mg": 1.6, "vitamin_d_mcg": 0.1, "vitamin_c_mg": 0.0, "vitamin_b12_mcg": 0.1,
    }),
]


def _match_reference(name: str) -> dict[str, float] | None:
    low = " " + re.sub(r"\s+", " ", (name or "").lower()).strip() + " "
    for keys, profile in _REFERENCE_PROFILES:
        for kw in keys:
            if kw in low:
                return profile
    return None


def estimate_item_micros(item: dict) -> tuple[dict[str, float], bool]:
    """Return all 9 micronutrients for a single logged meal item.
    Uses stored values first; falls back to TKPI/USDA per-100g reference scaled by weight_g.
    """
    weight_g = max(0.0, float(item.get("weight_g") or 0.0))
    scale = weight_g / 100.0
    ref = _match_reference(item.get("item_name") or "")
    carbs_g = max(0.0, float(item.get("carbs_g") or 0.0))
    protein_g = max(0.0, float(item.get("protein_g") or 0.0))

    out: dict[str, float] = {}
    used_est = False
    for k in MICRO_FIELDS:
        stored = item.get(k)
        if stored is not None:
            out[k] = max(0.0, float(stored))
        elif ref is not None:
            out[k] = round(ref[k] * scale, 2)
            used_est = True
        else:
            # Conservative generic fallback for unmapped foods so totals remain realistic
            used_est = True
            if k == "sugar_g":
                out[k] = round(min(carbs_g * 0.12, 15.0 * scale), 2)
            elif k == "sodium_mg":
                out[k] = round(140.0 * scale, 1)
            elif k == "magnesium_mg":
                out[k] = round(18.0 * scale, 1)
            elif k == "potassium_mg":
                out[k] = round(160.0 * scale, 1)
            elif k == "calcium_mg":
                out[k] = round(22.0 * scale, 1)
            elif k == "iron_mg":
                out[k] = round(0.6 * scale, 2)
            elif k == "vitamin_b12_mcg":
                out[k] = round(0.15 * scale, 2) if protein_g >= 8.0 else 0.0
            else:
                out[k] = 0.0
    return out, used_est


def sum_daily_micronutrients(confirmed_meals: list[dict]) -> dict[str, float | bool]:
    """Aggregate real fiber_g + 9 micronutrients across all confirmed meals for a day."""
    items = [i for m in (confirmed_meals or []) for i in (m.get("items") or [])]
    if not items:
        return {
            "fiber_g": 0.0,
            **{k: 0.0 for k in MICRO_FIELDS},
            "micro_estimated": False,
        }

    fiber_sum = 0.0
    micro_sums = {k: 0.0 for k in MICRO_FIELDS}
    any_est = False

    for item in items:
        if item.get("fiber_g") is not None:
            fiber_sum += max(0.0, float(item["fiber_g"]))
        m_vals, est = estimate_item_micros(item)
        if est:
            any_est = True
        for k in MICRO_FIELDS:
            micro_sums[k] += m_vals[k]

    result: dict[str, float | bool] = {
        "fiber_g": round(fiber_sum, 1),
        "micro_estimated": any_est,
    }
    for k, val in micro_sums.items():
        if k.endswith("_mg"):
            result[k] = round(val, 1)
        else:
            result[k] = round(val, 2)
    return result
