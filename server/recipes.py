"""Bilingual recipes. Amounts are grams of the catalog food in its stated preparation."""
import re
from dataclasses import dataclass
from .nutrition import NUTRIENTS

@dataclass(frozen=True)
class Recipe:
    slug: str
    title: tuple
    meals: tuple
    ingredients: tuple
    steps: tuple

# Each ingredient entry carries its English portion label. The Indonesian label comes from the catalog.
RECIPES = (
    Recipe("oat-stroberi", ("Bubur oat stroberi dengan Greek yoghurt", "Strawberry oats with Greek yogurt"),
           ("breakfast", "snack"),
           (("169705", 50, "Dry whole oats"), ("170894", 150, "Plain nonfat Greek yogurt"),
            ("167762", 80, "Fresh strawberries")),
           (("Masak oat dengan air sesuai petunjuk kemasan hingga lunak. Berat oat di daftar bahan adalah berat kering.",
             "Cook the oats in water according to the package until tender. The listed oat weight is dry."),
            ("Angkat dan biarkan agak dingin. Tambahkan yoghurt dan irisan stroberi.",
             "Let the oats cool slightly. Spoon the yogurt over them and top with sliced strawberries."))),
    Recipe("nasi-ayam", ("Nasi merah ayam panggang dan bayam", "Roast chicken with brown rice and spinach"),
           ("lunch", "dinner"),
           (("AP005", 175, "Cooked brown rice"), ("171477", 105, "Skinless roast chicken breast, cooked weight"),
            ("DR008", 75, "Fresh spinach"), ("171413", 6, "Olive oil")),
           (("Masak nasi merah. Panggang dada ayam tanpa kulit hingga suhu tengahnya mencapai 74 °C. Timbang nasi dan ayam setelah matang.",
             "Cook the brown rice. Roast the skinless chicken breast to an internal temperature of 74 °C. Weigh both rice and chicken after cooking."),
            ("Timbang bayam sebelum dimasak, lalu tumis dengan minyak yang tercantum sampai layu. Sajikan dengan nasi dan irisan ayam.",
             "Weigh the spinach raw and sauté it in the listed oil until wilted. Serve with the rice and sliced chicken."))),
    Recipe("tempe-wijen", ("Nasi tempe wijen dan buncis", "Sesame tempeh rice with green beans"),
           ("lunch", "dinner"),
           (("AP005", 155, "Cooked brown rice"), ("CP077", 95, "Plain tempeh, raw weight"),
            ("DR013", 85, "Fresh green beans"), ("171016", 5, "Sesame oil")),
           (("Masak nasi merah, lalu timbang porsi matangnya. Timbang tempe dan buncis sebelum dimasak. Potong kecil dan kukus hingga matang.",
             "Cook the brown rice and weigh the cooked portion. Weigh the tempeh and beans raw, cut them into small pieces and steam until cooked."),
            ("Panaskan minyak wijen dengan api kecil. Aduk tempe dan buncis di wajan hingga terlapisi, lalu sajikan bersama nasi.",
             "Warm the sesame oil over low heat. Toss the tempeh and beans in the oil and serve over the rice."))),
    Recipe("nila-jagung", ("Nila panggang dengan nasi dan jagung", "Grilled tilapia with rice and sweet corn"),
           ("lunch", "dinner"),
           (("175177", 125, "Grilled tilapia, cooked weight"), ("AP001", 135, "Cooked white rice"),
            ("AP012", 65, "Boiled yellow corn kernels"), ("DR016", 65, "Fresh choy sum"), ("171413", 4, "Olive oil")),
           (("Masak nasi dan rebus jagung. Olesi nila dengan minyak yang tercantum, lalu panggang hingga suhu tengahnya mencapai 63 °C.",
             "Cook the rice and boil the corn. Brush the tilapia with the listed oil and grill to an internal temperature of 63 °C."),
            ("Kukus caisin yang sudah ditimbang mentah. Timbang porsi nasi, jagung, dan ikan setelah matang, lalu sajikan bersama.",
             "Weigh the choy sum raw and steam it. Weigh the cooked portions of rice, corn and fish, then serve together."))),
    Recipe("telur-alpukat", ("Nasi telur, alpukat, dan bayam", "Egg and avocado rice with spinach"),
           ("breakfast", "lunch", "dinner"),
           (("AP005", 155, "Cooked brown rice"), ("173424", 100, "Hard-boiled egg, peeled"),
            ("171705", 60, "Fresh avocado flesh"), ("DR008", 65, "Fresh spinach")),
           (("Masak nasi. Rebus telur sampai kuning dan putih telur padat. Kupas, lalu timbang nasi matang dan telur sesuai porsi.",
             "Cook the rice. Boil the eggs until both yolk and white are firm. Peel the eggs and weigh them and the cooked rice for your portion."),
            ("Timbang bayam mentah lalu kukus. Sajikan di atas nasi bersama telur dan irisan daging alpukat.",
             "Weigh the spinach raw, then steam it. Top the rice with spinach, egg and slices of avocado flesh."))),
    Recipe("oat-pisang", ("Bubur oat pisang dan selai kacang", "Banana and peanut butter porridge"),
           ("breakfast", "snack"),
           (("169705", 55, "Dry whole oats"), ("173944", 95, "Peeled banana"),
            ("172470", 16, "Unsalted smooth peanut butter")),
           (("Timbang oat kering. Masak dalam air sesuai petunjuk kemasan hingga lunak.",
             "Weigh the oats dry, then cook them in water as directed on the package until tender."),
            ("Lumatkan separuh pisang ke dalam bubur. Tambahkan selai kacang dan sisa pisang yang sudah diiris.",
             "Mash half the banana into the porridge. Top with peanut butter and slices of the remaining banana."))),
    Recipe("yoghurt-pepaya", ("Greek yoghurt, pepaya, dan jambu biji", "Greek yogurt with papaya and guava"),
           ("snack", "breakfast"),
           (("170894", 150, "Plain nonfat Greek yogurt"), ("169926", 100, "Fresh papaya flesh"),
            ("173044", 65, "Fresh guava, edible portion")),
           (("Cuci buah. Kupas pepaya dan buang bijinya. Timbang bagian buah yang akan dimakan lalu potong dadu.",
             "Wash the fruit. Peel and deseed the papaya. Weigh the edible portions, then dice them."),
            ("Tuang yoghurt ke mangkuk, tambahkan pepaya dan jambu biji. Sajikan dingin.",
             "Spoon the yogurt into a bowl, add the papaya and guava and serve chilled."))),
    Recipe("nasi-salmon", ("Nasi salmon panggang dan alpukat", "Roast salmon and avocado rice"),
           ("lunch", "dinner"),
           (("AP005", 150, "Cooked brown rice"), ("175168", 110, "Cooked Atlantic salmon"),
            ("171705", 55, "Fresh avocado flesh"), ("DR013", 75, "Fresh green beans")),
           (("Masak nasi merah. Panggang salmon di atas kertas panggang hingga suhu tengah mencapai 63 °C. Timbang porsi ikan dan nasi setelah matang.",
             "Cook the brown rice. Roast the salmon on baking paper to an internal temperature of 63 °C. Weigh the rice and fish after cooking."),
            ("Timbang buncis mentah, lalu kukus hingga lunak. Sajikan dengan nasi, salmon, dan irisan alpukat.",
             "Weigh the green beans raw and steam until tender. Serve with the rice, salmon and sliced avocado."))),
)

# Meal shares are editable planning assumptions, not clinical thresholds.
SHARE = {"breakfast": .25, "lunch": .30, "dinner": .30, "snack": .15}
MEAL_WORDS = {"breakfast": "sarapan|makan pagi|breakfast", "lunch": "makan siang|lunch",
              "dinner": "makan malam|dinner", "snack": "camilan|cemilan|snack"}
GOAL_WORDS = {"lose": "menurunkan|turunkan|penurunan|turun|cutting|lose|loss",
              "gain": "menaikkan|naikkan|kenaikan|naik|bulking|gain",
              "maintain": "menjaga|jaga|mempertahankan|stabil|maintain|maintenance"}
FOOD_TERMS = {
    "169705": "oat|oats|oatmeal|bubur|porridge", "170894": "greek|yoghurt|yogurt|susu|dairy|milk",
    "167762": "stroberi|strawberry|strawberries", "AP005": "nasi merah|brown rice",
    "AP001": "nasi putih|white rice", "AP001 AP005": "nasi|rice", "171477": "ayam|chicken", "DR008": "bayam|spinach",
    "171413": "zaitun|olive", "CP077": "tempe|tempeh", "DR013": "buncis|green beans",
    "171016": "wijen|sesame", "175177": "nila|tilapia", "175168": "salmon",
    "175177 175168": "ikan|fish", "175177 175168 171477":"panggang|grilled|grill|roast|roasted", "AP012": "jagung|corn", "DR016": "caisin|choy sum",
    "173424": "telur|egg|eggs", "171705": "alpukat|avocado", "173944": "pisang|banana",
    "172470": "selai kacang|peanut butter|kacang|peanuts?", "169926": "pepaya|papaya",
    "173044": "jambu biji|jambu|guava",
}
QUALIFIER = r"\b(tanpa|kecuali|hindari|tidak pakai|without|no|exclude|dengan|pakai|menggunakan|with|but with)\b"
INCLUDE_MARKERS = {"dengan", "pakai", "menggunakan", "with", "but with"}
# Recognize the most specific ingredient phrase first, e.g. "brown rice" before "rice".
INGREDIENTS = sorted(((word, set(ids.split())) for ids, synonyms in FOOD_TERMS.items()
                      for word in synonyms.split("|")), key=lambda term: -len(term[0]))
GENERIC = set("""apa apakah bisa boleh bantu berikan beri carikan cari pilih pilihan rekomendasi rekomendasikan
menu resep makanan makan masakan bahan buat membuat dengan dari saya aku untuk program berat badan bb ingin
yang dan atau hari ini dong sehat porsi ada diet a an the me my what can i have suggest recommend
recommended recipe recipes meal meals dishes dish food for to weight body with and or healthy please today
tinggi high rich protein serat fiber fibre in nabati vegan vegetarian lebih more less calories kalori
menggunakan pakai berbahan berbasis dasar enak saja turun naik menjaga apakah kamu saya ingin makanannya
eat eating would like containing some show recipe keep keeping losing gaining help today suitable cocok rekomendasinya dong lagi""".split())

def contains(text, pattern):
    return re.search(r"\b(?:" + pattern + r")\b", text)

def parse_request(query, goal, meal):
    query = " ".join(re.findall(r"[\w]+", query.casefold()))
    for value, pattern in GOAL_WORDS.items():
        if contains(query, pattern):
            goal = value
    for value, pattern in MEAL_WORDS.items():
        if contains(query, pattern):
            meal = value
    include, exclude, remaining = [], [], []
    parts = re.split(QUALIFIER, query)
    for i in range(0, len(parts), 2):
        clause = parts[i]
        selected = include if not i or parts[i-1] in INCLUDE_MARKERS else exclude
        for word, ids in INGREDIENTS:
            pattern = r"\b(?:" + word + r")\b"
            clause, count = re.subn(pattern, " ", clause)
            if count:
                selected.append(ids)
        remaining.append(clause)
    remainder = " ".join(remaining)
    for pattern in (*GOAL_WORDS.values(), *MEAL_WORDS.values()):
        remainder = re.sub(r"\b(?:" + pattern + r")\b", " ", remainder)
    unknown = set(remainder.split()) - GENERIC
    return goal, meal, include, exclude, unknown, query

def recommend(c, target, meal, include, exclude, query, language):
    ix = int(language == "en")
    catalog_ids = sorted({f for recipe in RECIPES for f, _, _ in recipe.ingredients})
    rows = c.all("SELECT * FROM foods WHERE created_by_user_id IS NULL AND id IN (" +
                 ",".join("?" for _ in catalog_ids) + ")", catalog_ids)
    foods = {f["id"]: f for f in rows}
    kcal_budget = target["target_calories"] * SHARE[meal]
    ranked = []
    for recipe in RECIPES:
        ids = {f for f, _, _ in recipe.ingredients}
        if meal not in recipe.meals or not ids.issubset(foods):
            continue
        if any(not ids.intersection(group) for group in include) or any(ids.intersection(group) for group in exclude):
            continue
        animal = {"171477", "175168", "175177"}
        if contains(query, "vegan|nabati"):
            animal |= {"173424", "170894"}
        if contains(query, "vegan|vegetarian|nabati") and ids.intersection(animal):
            continue
        base = sum(foods[f]["calories"] * grams / 100 for f, grams, _ in recipe.ingredients)
        # Bound the baseline serving, then preserve the profile's goal adjustment.
        maintenance = target["tdee_kcal"]
        baseline_scale = max(.65, min(1.5, maintenance * SHARE[meal] / base))
        scale = baseline_scale * target["target_calories"] / maintenance
        parts = [dict(food={**foods[f], "name": english if ix else foods[f]["name"]},
                      grams=max(1, round(grams * scale))) for f, grams, english in recipe.ingredients]
        totals = {}
        for key in (*NUTRIENTS, "fiber_g"):
            if all(p["food"][key] is not None for p in parts):
                totals[key] = round(sum(p["food"][key] * p["grams"] / 100 for p in parts), 2)
            else:
                totals[key] = None
        score = abs(totals["calories"] - kcal_budget) / kcal_budget
        for key in NUTRIENTS[1:]:
            budget = target[key] * SHARE[meal]
            score += .20 * abs(totals[key] - budget) / max(1, budget)
        if contains(query, "protein"):
            score -= totals["protein_g"] / totals["calories"] * 12
        if contains(query, "serat|fibre|fiber"):
            score -= (totals["fiber_g"] or 0) / totals["calories"] * 25
        ranked.append((score, dict(id=recipe.slug, title=recipe.title[ix], ingredients=parts,
                                  steps=[s[ix] for s in recipe.steps], totals=totals)))
    return [r for _, r in sorted(ranked, key=lambda pair: pair[0])]
