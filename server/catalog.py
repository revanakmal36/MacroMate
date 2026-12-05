"""Shared global food catalog (identical across users) + per-user non-duplicate AI photo estimates."""
import re
from collections import defaultdict

SOURCE_PRIORITY = {
    "tkpi_kemenkes": 100,
    "usda": 95,
    "myfcd": 85,
    "openfoodfacts": 75,
    "community_catalog": 65,
    "user_custom": 60,
    "tkpi_estimate": 50,
    "ai_estimate": 30,
}


def normalize_food_name(name: str) -> str:
    """Normalize a food name for reliable duplicate detection."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (name or "").casefold())
    return " ".join(cleaned.split())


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


def find_existing_food(c, name: str) -> dict | None:
    """Find an existing non-AI food in the shared global catalog matching the normalized name."""
    target = normalize_food_name(name)
    if not target:
        return None
    rows = c.all("SELECT * FROM foods WHERE source != 'ai_estimate'")
    matches = [r for r in rows if normalize_food_name(r["name"]) == target]
    if not matches:
        return None
    matches.sort(key=validity_score, reverse=True)
    return matches[0]


def find_user_ai_estimate(c, user_id: str, name: str) -> dict | None:
    """Find an existing AI photo estimate for the same user & normalized food name to prevent duplicates."""
    target = normalize_food_name(name)
    if not target:
        return None
    rows = c.all(
        "SELECT * FROM foods WHERE source = 'ai_estimate' AND created_by_user_id = ?",
        (user_id,),
    )
    matches = [r for r in rows if normalize_food_name(r["name"]) == target]
    if not matches:
        return None
    matches.sort(key=validity_score, reverse=True)
    return matches[0]


def deduplicate_foods(c) -> dict:
    """
    1. Promote all non-AI foods to the shared global catalog (created_by_user_id = NULL)
       so every user sees the exact same catalog.
    2. Deduplicate global non-AI foods by normalized name, keeping the single most valid entry.
    3. Keep AI photo estimates (source='ai_estimate') scoped per user (different users may differ),
       but eliminate duplicate scans of the same menu for the same user (and replace any AI estimate
       that already has an official global catalog entry).
    """
    # Ensure all non-AI catalog items are globally shared across every user.
    c.run("UPDATE foods SET created_by_user_id=NULL WHERE source!='ai_estimate' AND created_by_user_id IS NOT NULL")

    rows = c.all("SELECT * FROM foods")
    global_groups: dict[str, list[dict]] = defaultdict(list)
    ai_groups: dict[tuple[str | None, str], list[dict]] = defaultdict(list)

    for row in rows:
        key = normalize_food_name(row["name"])
        if not key:
            continue
        if row["source"] == "ai_estimate":
            ai_groups[(row["created_by_user_id"], key)].append(row)
        else:
            global_groups[key].append(row)

    removed = 0
    merged_groups = 0
    global_winners: dict[str, dict] = {}

    # Deduplicate shared global catalog
    for key, items in global_groups.items():
        items.sort(key=validity_score, reverse=True)
        winner = items[0]
        global_winners[key] = winner
        if len(items) > 1:
            merged_groups += 1
            for loser in items[1:]:
                c.run("UPDATE meal_log_items SET food_id=? WHERE food_id=?", (winner["id"], loser["id"]))
                c.run("DELETE FROM user_hidden_foods WHERE food_id=?", (loser["id"],))
                c.run("DELETE FROM foods WHERE id=?", (loser["id"],))
                removed += 1

    # Deduplicate per-user AI photo estimates (keep separate across different users, no duplicates per user)
    for (uid_owner, key), items in ai_groups.items():
        if key in global_winners:
            # Official global catalog already has this food: point history to global entry & remove AI duplicate.
            winner = global_winners[key]
            merged_groups += 1
            for loser in items:
                c.run("UPDATE meal_log_items SET food_id=? WHERE food_id=?", (winner["id"], loser["id"]))
                c.run("DELETE FROM user_hidden_foods WHERE food_id=?", (loser["id"],))
                c.run("DELETE FROM foods WHERE id=?", (loser["id"],))
                removed += 1
        elif len(items) > 1:
            items.sort(key=validity_score, reverse=True)
            winner = items[0]
            merged_groups += 1
            for loser in items[1:]:
                c.run("UPDATE meal_log_items SET food_id=? WHERE food_id=?", (winner["id"], loser["id"]))
                c.run("DELETE FROM user_hidden_foods WHERE food_id=?", (loser["id"],))
                c.run("DELETE FROM foods WHERE id=?", (loser["id"],))
                removed += 1

    return {"merged_groups": merged_groups, "removed_duplicates": removed}
