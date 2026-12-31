import asyncio
"""Responsive, natural nutrition, workout, and health assistant powered by Gemini/Groq/Ollama."""
import json
import logging
import os
import re
from typing import Literal
from urllib.parse import quote_plus
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from . import auth, recipes, vision, workouts
from .db import db
from .models import Biometrics
from .nutrition import NUTRIENTS, calculate, today
from .micronutrients import sum_daily_micronutrients
from .activities import get_day_activity_summary

router = APIRouter()
logger = logging.getLogger("uvicorn.error")

EVIDENCE = {
    "protein": (
        "EFSA · Dietary Reference Values for protein",
        "https://doi.org/10.2903/j.efsa.2012.2557",
        "Population reference intake for healthy adults: 0.83 g/kg/day.",
    ),
    "training": (
        "Morton et al. · British Journal of Sports Medicine",
        "https://doi.org/10.1136/bjsports-2017-097608",
        "For resistance-trained healthy adults, muscle gain benefits plateau around ~1.6 g protein/kg/day.",
    ),
    "diet": (
        "WHO · Healthy diet",
        "https://www.who.int/news-room/fact-sheets/detail/healthy-diet",
        "Aim for >=25 g dietary fibre and >=400 g fruits/vegetables daily; limit free sugars <10% energy and salt <5 g/day.",
    ),
    "energy": (
        "Hall et al. · The Lancet",
        "https://doi.org/10.1016/S0140-6736(11)60812-X",
        "Body weight changes depend on energy balance over time rather than a single day's intake.",
    ),
    "intake": (
        "NHS · Malnutrition",
        "https://www.nhs.uk/conditions/malnutrition/",
        "Persistent inadequate intake can lead to undernutrition; seek medical advice for unintentional weight loss.",
    ),
    "photo": (
        "AI for Dietary Assessment · Scoping Review",
        "https://pubmed.ncbi.nlm.nih.gov/39546777/",
        "Photo-based portion estimates can carry error; review grams before logging.",
    ),
    "activity": (
        "WHO · Physical Activity Guidelines (2020)",
        "https://www.who.int/publications/i/item/9789240015128",
        "Adults should aim for 150–300 min/week moderate aerobic activity plus >=2 days/week muscle strengthening.",
    ),
    "menu": (
        "VibeFuel · Katalog Gizi TKPI & USDA",
        "https://repository.kemkes.go.id/book/777",
        "Meal suggestions are computed from TKPI Kemenkes 2017 & USDA SR Legacy.",
    ),
    "compendium": (
        "Herrmann et al. (2024) · 2024 Adult Compendium of Physical Activities (JSHS)",
        "https://doi.org/10.1016/j.jshs.2023.10.010",
        "Standardized MET values for physical activities, walking, resistance training, and home workouts.",
    ),
    "acsm": (
        "Garber et al. (2011) · ACSM Position Stand (MSSE)",
        "https://doi.org/10.1249/MSS.0b013e318213fefb",
        "Net active energy expenditure equation using (MET - 1.0) × 3.5 × body weight (kg) / 200 per minute.",
    ),
}

MENU_KEYWORDS = (
    "menu", "resep", "makan siang", "sarapan", "makan malam", "camilan", "snack",
    "makan apa", "lauk", "breakfast", "lunch", "dinner", "recipe", "meal",
    "rekomendasi makan", "ide makan", "saran makan",
)
WORKOUT_KEYWORDS = (
    "olahraga", "latihan", "gerakan", "workout", "exercise", "gym", "kardio", "cardio",
    "lari", "jogging", "push up", "push-up", "squat", "plank", "otot", "stamina",
    "stretching", "peregangan", "fleksibilitas", "bakar lemak", "di rumah", "tanpa alat",
    "bodyweight", "aktivitas fisik", "fitness",
)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=3000)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=800, pattern=r"\S")
    history: list[Turn] = Field(default_factory=list, max_length=6)
    language: Literal["id", "en"] = "id"
    include_context: bool = False
    activity_summary: dict | None = None


class Answer(BaseModel):
    text: str = Field(min_length=1, max_length=3500)
    sources: list[str] = Field(default_factory=list, max_length=9)


def _parse_answer(raw: str) -> Answer:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict) and data.get("text"):
            raw_sources = data.get("sources") or []
            if not isinstance(raw_sources, list):
                raw_sources = []
            valid_sources = [str(k) for k in raw_sources if str(k) in EVIDENCE]
            return Answer(text=str(data["text"]).strip(), sources=valid_sources)
    except (ValueError, TypeError):
        pass
    # Fallback: if model returned plain conversational text instead of JSON, still use it!
    if cleaned:
        return Answer(text=cleaned[:3500], sources=[])
    raise ValueError("Empty model response")


def _detect_meal_type(q: str) -> str:
    ql = q.casefold()
    if any(k in ql for k in ("sarapan", "pagi", "breakfast")):
        return "breakfast"
    if any(k in ql for k in ("makan malam", "malam", "dinner")):
        return "dinner"
    if any(k in ql for k in ("camilan", "ngemil", "snack", "sore")):
        return "snack"
    return "lunch"


def _detect_workout_goal(q: str, default_goal: str) -> str:
    ql = q.casefold()
    if any(k in ql for k in ("di rumah", "tanpa alat", "bodyweight", "home")):
        return "home"
    if any(k in ql for k in ("stamina", "kardio", "cardio", "lari", "napas", "daya tahan")):
        return "stamina"
    if any(k in ql for k in ("fleksibilitas", "peregangan", "stretching", "postur", "kaku", "bungkuk", "yoga", "mobilitas")):
        return "flexibility"
    if any(k in ql for k in ("otot", "massa otot", "bulking", "naik berat", "menaikkan", "strength", "beban", "gain")):
        return "gain"
    if any(k in ql for k in ("turun berat", "menurunkan", "bakar lemak", "diet", "cutting", "kurus", "fat loss", "lose")):
        return "lose"
    return default_goal if default_goal in workouts.GOAL_PLANS else "maintain"


def _user_profile(user_id: str) -> dict | None:
    with db() as c:
        return c.one(
            """SELECT b.*, u.birth_date, u.gender FROM daily_targets t
               JOIN user_biometrics b ON b.id=t.biometric_id JOIN users u ON u.id=t.user_id
               WHERE t.user_id=? AND t.is_active=1""",
            (user_id,),
        )


def _daily_context(user_id: str) -> dict | None:
    day = str(today())
    with db() as c:
        target = c.one(
            """SELECT t.target_calories, t.carbs_g, t.protein_g, t.fat_g, b.goal_type, b.macro_mode, b.weight_kg, b.target_weight_kg
               FROM daily_targets t JOIN user_biometrics b ON b.id=t.biometric_id
               WHERE t.user_id=? AND t.effective_date<=? ORDER BY t.revision DESC LIMIT 1""",
            (user_id, day),
        )
        if not target:
            return None
        items = c.all(
            """SELECT i.*
               FROM meal_log_items i JOIN meal_logs m ON m.id=i.meal_log_id
               WHERE m.user_id=? AND m.logged_date=? AND m.status='confirmed'
               ORDER BY m.created_at, i.id""",
            (user_id, day),
        )
        water = c.one(
            "SELECT COALESCE(SUM(amount_ml),0) AS ml FROM water_logs WHERE user_id=? AND logged_date=?",
            (user_id, day),
        )
        cat_count = c.one("SELECT COUNT(*) AS n FROM foods")
        act_summary = get_day_activity_summary(c, user_id, day)
    consumed = {k: round(sum(float(i.get(k) or 0.0) for i in items), 1) for k in NUTRIENTS}
    micros = sum_daily_micronutrients([{"status": "confirmed", "items": items}])
    consumed.update(micros)
    remaining = {
        "calories": round(float(target["target_calories"]) - consumed["calories"], 1),
        "carbs_g": round(float(target["carbs_g"]) - consumed["carbs_g"], 1),
        "protein_g": round(float(target["protein_g"]) - consumed["protein_g"], 1),
        "fat_g": round(float(target["fat_g"]) - consumed["fat_g"], 1),
    }
    water_target_ml = int(max(1500, min(3500, round(float(target["weight_kg"]) * 35 / 50) * 50)))
    return {
        "date": day,
        "goal_type": target["goal_type"],
        "weight_kg": target["weight_kg"],
        "target_weight_kg": target.get("target_weight_kg"),
        "target_calories": round(float(target["target_calories"]), 1),
        "consumed": consumed,
        "remaining": remaining,
        "logged_foods_today": [f"{i['item_name']} ({round(float(i['weight_g']))}g)" for i in items[:15]],
        "water_ml": int(water["ml"]) if water else 0,
        "water_target_ml": water_target_ml,
        "catalog_foods_count": int(cat_count["n"]) if cat_count else 0,
        "activity_today": {
            "sessions": act_summary["sessions"],
            "activity_kcal": act_summary.get("activity_kcal", 0),
            "steps_kcal": act_summary.get("steps_kcal", 0),
            "total_kcal": act_summary.get("total_kcal", 0),
            "steps": (act_summary.get("wearable") or {}).get("steps"),
            "items": [f"{a['type']} {a['dur']}m ({a['kcal']} kkal aktif, {a['source']})" for a in act_summary["items"][:8]],
        } if (act_summary["sessions"] or act_summary.get("steps_kcal", 0) > 0) else None,
        "wearable_today": act_summary.get("wearable"),
    }


def _menu_suggestions(user_id: str, question: str, lang: str) -> tuple[str, list[dict]]:
    prof = _user_profile(user_id)
    if not prof:
        return "lunch", []
    meal_guess = _detect_meal_type(question)
    with db() as c:
        goal, meal, include, exclude, unknown, query = recipes.parse_request(question, prof["goal_type"], meal_guess)
        bio = Biometrics(**{k: prof[k] for k in Biometrics.model_fields}).model_copy(update={"goal_type": goal})
        target = calculate(prof, bio, today())
        items = recipes.recommend(c, target, meal, include if not unknown else set(), exclude, "" if unknown else query, lang)
        if not items:
            items = recipes.recommend(c, target, meal, set(), set(), "", lang)
    return meal, items[:3]


def _workout_suggestions(user_id: str, question: str, lang: str) -> dict | None:
    prof = _user_profile(user_id)
    if not prof:
        return None
    goal = _detect_workout_goal(question, prof["goal_type"])
    return workouts.recommend_workouts(prof, lang, goal_override=goal)


def _format_menu_fallback(meal: str, items: list[dict], ctx: dict | None, lang: str) -> dict:
    en = lang == "en"
    meal_names = {"breakfast": ("sarapan", "breakfast"), "lunch": ("makan siang", "lunch"), "dinner": ("makan malam", "dinner"), "snack": ("camilan", "snack")}
    mlabel = meal_names.get(meal, ("makan", "meal"))[1 if en else 0]
    if not items:
        return {
            "text": "Lengkapi data profilmu terlebih dahulu agar saya bisa menghitung rekomendasi menu." if not en else "Complete your profile first for personalized meal ideas.",
            "sources": [],
            "mode": "menu_guide",
        }
    lines = []
    if ctx:
        rem = ctx["remaining"]
        lines.append(
            f"Dengan sisa target hari ini sekitar {rem['calories']} kkal (protein {rem['protein_g']} g), berikut rekomendasi {mlabel}:"
            if not en else f"With ~{rem['calories']} kcal remaining today (protein {rem['protein_g']} g), here are {mlabel} ideas:"
        )
    else:
        lines.append(f"Berikut rekomendasi menu {mlabel} sesuai target kalorimu:" if not en else f"Here are {mlabel} recommendations for your target:")
    sources = [{"name": EVIDENCE["menu"][0], "url": EVIDENCE["menu"][1]}]
    for idx, r in enumerate(items, 1):
        tot = r["totals"]
        ing_str = ", ".join(f"{i['food']['name']} {round(i['grams'])} g" for i in r["ingredients"])
        lines.append(
            f"{idx}. {r['title']} — {round(tot['calories'])} {'kcal' if en else 'kkal'} "
            f"(Protein {round(tot['protein_g'], 1)} g, {'Carbs' if en else 'Karbo'} {round(tot['carbs_g'], 1)} g, "
            f"{'Fat' if en else 'Lemak'} {round(tot['fat_g'], 1)} g)\n   {'Ingredients' if en else 'Bahan'}: {ing_str}"
        )
        q_yt = quote_plus(("recipe " if en else "resep ") + r["title"])
        sources.append({"name": f"YouTube: {r['title']}", "url": f"https://www.youtube.com/results?search_query={q_yt}"})
    return {"text": "\n\n".join(lines), "sources": sources[:4], "mode": "menu_guide"}


def _format_workout_fallback(plan: dict | None, lang: str) -> dict:
    en = lang == "en"
    if not plan:
        return {"text": "Lengkapi profil terlebih dahulu untuk saran olahraga." if not en else "Complete your profile first for workout suggestions.", "sources": [], "mode": "workout_guide"}
    lines = [
        f"{'Workout plan' if en else 'Rekomendasi olahraga'}: {plan['title']} "
        f"({'Cardio' if en else 'Kardio'} {plan['weekly_cardio_min'][0]}–{plan['weekly_cardio_min'][1]} {'min/wk' if en else 'menit/minggu'}, "
        f"{'Strength' if en else 'Kekuatan'} {plan['strength_days']}, {plan['daily_steps']})."
    ]
    sources = [{"name": EVIDENCE["activity"][0], "url": EVIDENCE["activity"][1]}]
    for s in plan["sessions"][:2]:
        lines.append(f"• {s['name']} ({s['frequency']}, {s['duration_min']} {'min' if en else 'menit'}, ≈ {s['estimated_kcal']} {'kcal' if en else 'kkal'}):")
        for ex in s["exercises"][:3]:
            step_preview = ex["tutorial"][0] if ex["tutorial"] else ""
            lines.append(f"  - {ex['name']} ({ex['sets_reps']}): {step_preview}")
            if len(sources) < 4:
                sources.append({"name": f"YouTube: {ex['name']}", "url": ex["youtube_url"]})
    return {"text": "\n".join(lines), "sources": sources[:4], "mode": "workout_guide"}


def _offline_fallback(user_id: str, question: str, lang: str, ctx: dict | None, wants_menu: bool, wants_workout: bool) -> dict:
    if wants_menu:
        meal, items = _menu_suggestions(user_id, question, lang)
        return _format_menu_fallback(meal, items, ctx, lang)
    if wants_workout:
        plan = _workout_suggestions(user_id, question, lang)
        return _format_workout_fallback(plan, lang)

    q = question.casefold()
    en = lang == "en"
    if any(w in q for w in ("apa kabar", "how are you", "gimana kabar", "kabarmu")):
        return {
            "text": "Kabar baik! Siap menemani target gizi dan olahragamu hari ini. Ada yang mau ditanyakan soal makanan, makro, atau latihan?"
            if not en else "Doing great! Ready to help with your nutrition and workouts today. What would you like to ask?",
            "sources": [],
            "mode": "conversation",
        }
    if any(w in q for w in ("carb", "karbo", "nasi", "roti", "gula")):
        return {
            "text": (
                "Karbohidrat bukan musuh—ia sumber energi utama tubuh dan otak, terutama jika kamu aktif atau ingin menaikkan massa otot. "
                "Yang terpenting adalah porsi sesuai target kalori harian serta kualitasnya: utamakan karbohidrat kompleks tinggi serat "
                "(nasi merah, oat, kentang, ubi, buah, sayur) dan batasi gula bebas di bawah 10% energi harian (WHO). "
                "Makan karbo berlebihan melampaui kebutuhan kalori harian baru dapat memicu surplus energi dan kenaikan lemak."
                if not en else
                "Carbs aren't inherently bad—they are your body's main energy source, especially if you're active or building muscle. "
                "What matters is total calorie balance and quality: prioritize high-fiber whole carbs (oats, brown rice, potatoes, fruits, vegetables) "
                "and keep free sugars under 10% of daily energy (WHO)."
            ),
            "sources": [{"name": EVIDENCE["diet"][0], "url": EVIDENCE["diet"][1]}, {"name": EVIDENCE["energy"][0], "url": EVIDENCE["energy"][1]}],
            "mode": "reference_fallback",
        }
    if any(w in q for w in ("protein", "otot", "muscle")):
        return {
            "text": "EFSA menetapkan rujukan umum 0,83 g protein/kg BB/hari untuk dewasa sehat, sedangkan studi latihan beban melaporkan manfaat pembentukan otot mulai optimal di sekitar 1,6 g/kg BB/hari."
            if not en else "EFSA sets a general reference of 0.83 g protein/kg/day for healthy adults, while resistance-training studies show lean mass gains plateau around ~1.6 g/kg/day.",
            "sources": [{"name": EVIDENCE["protein"][0], "url": EVIDENCE["protein"][1]}, {"name": EVIDENCE["training"][0], "url": EVIDENCE["training"][1]}],
            "mode": "reference_fallback",
        }
    if any(w in q for w in ("lemak", "fat", "minyak", "gorengan")):
        return {
            "text": "Lemak tetap dibutuhkan tubuh (sekitar 20–30% energi harian) untuk hormon dan penyerapan vitamin A, D, E, K. Utamakan lemak tak jenuh (alpukat, ikan, kacang, minyak zaitun) dan batasi lemak jenuh serta lemak trans."
            if not en else "Healthy fats (about 20–30% of daily calories) support hormones and vitamin absorption. Favor unsaturated sources like avocado, fish, nuts, and olive oil.",
            "sources": [{"name": EVIDENCE["diet"][0], "url": EVIDENCE["diet"][1]}],
            "mode": "reference_fallback",
        }
    if any(w in q for w in ("mikro", "micro", "natrium", "sodium", "garam", "magnesium", "kalium", "potassium", "kalsium", "calcium", "zat besi", "iron", "vitamin", "serat", "fiber")):
        if ctx and ctx.get("consumed"):
            c_m = ctx["consumed"]
            txt = (
                f"Ringkasan mikronutrisi tercatamu hari ini: Gula {c_m.get('sugar_g', 0)} g (batas maks 50 g), "
                f"Serat {c_m.get('fiber_g', 0)} g (target 30 g), Natrium {c_m.get('sodium_mg', 0)} mg (batas maks 2.000 mg), "
                f"Magnesium {c_m.get('magnesium_mg', 0)} mg, Kalium {c_m.get('potassium_mg', 0)} mg, Kalsium {c_m.get('calcium_mg', 0)} mg, "
                f"Zat Besi {c_m.get('iron_mg', 0)} mg, Vitamin D {c_m.get('vitamin_d_mcg', 0)} mcg, Vitamin C {c_m.get('vitamin_c_mg', 0)} mg, "
                f"dan Vitamin B12 {c_m.get('vitamin_b12_mcg', 0)} mcg. Tambahkan sayur hijau, buah, ikan/telur, atau kacang-kacangan untuk melengkapi yang masih rendah."
                if not en else
                f"Today's micronutrients: Sugar {c_m.get('sugar_g', 0)} g (max 50 g), Fiber {c_m.get('fiber_g', 0)} g (goal 30 g), "
                f"Sodium {c_m.get('sodium_mg', 0)} mg (max 2,000 mg), Magnesium {c_m.get('magnesium_mg', 0)} mg, Potassium {c_m.get('potassium_mg', 0)} mg, "
                f"Calcium {c_m.get('calcium_mg', 0)} mg, Iron {c_m.get('iron_mg', 0)} mg, Vitamin D {c_m.get('vitamin_d_mcg', 0)} mcg, "
                f"Vitamin C {c_m.get('vitamin_c_mg', 0)} mg, Vitamin B12 {c_m.get('vitamin_b12_mcg', 0)} mcg."
            )
            return {"text": txt, "sources": [{"name": EVIDENCE["diet"][0], "url": EVIDENCE["diet"][1]}], "mode": "reference_fallback"}
    if any(w in q for w in ("air", "minum", "hidrasi", "water")):
        return {
            "text": "Kebutuhan cairan harian umumnya sekitar 30–35 ml per kg berat badan (sekitar 2–2,5 liter/hari), dan perlu ditambah saat cuaca panas atau berolahraga."
            if not en else "Daily fluid needs are generally around 30–35 ml per kg body weight (~2–2.5 L/day), plus extra when exercising or in hot weather.",
            "sources": [],
            "mode": "reference_fallback",
        }
    return {
        "text": (
            "Layanan AI sedang sibuk sementara. Kamu tetap bisa menanyakan rekomendasi menu (misal: 'menu makan siang'), "
            "gerakan olahraga ('olahraga di rumah'), atau info makro seperti karbohidrat, protein, lemak, dan serat."
            if not en else
            "The AI provider is temporarily busy. You can still ask for meal ideas ('lunch menu'), workouts ('home workout'), or macro guidance (carbs, protein, fat, fiber)."
        ),
        "sources": [{"name": EVIDENCE["diet"][0], "url": EVIDENCE["diet"][1]}],
        "mode": "reference_fallback",
    }


async def _call_chat_provider(prov: str, messages: list[dict]) -> Answer:
    async with httpx.AsyncClient(timeout=httpx.Timeout(55, connect=6), trust_env=(prov != "ollama")) as client:
        if prov == "groq":
            groq_models = list(dict.fromkeys([
                os.getenv("GROQ_CHAT_MODEL") or "llama-3.3-70b-versatile",
                "llama-3.3-70b-versatile",
                "llama-3.1-8b-instant",
            ]))
            for gm in groq_models:
                res = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"].strip()},
                    json={
                        "model": gm,
                        "messages": messages,
                        "temperature": 0.45,
                        "max_completion_tokens": 1400,
                        "response_format": {"type": "json_object"},
                    },
                )
                if res.status_code in (400, 404, 429, 500, 502, 503, 504):
                    continue
                res.raise_for_status()
                return _parse_answer(res.json()["choices"][0]["message"]["content"])
            raise HTTPException(503, "Model chat Groq sedang sibuk.")

        if prov == "openrouter":
            res = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"].strip(),
                    "HTTP-Referer": "https://macro-mate-chi.vercel.app",
                    "X-Title": "VibeFuel",
                },
                json={
                    "model": os.getenv("OPENROUTER_CHAT_MODEL") or "google/gemini-2.5-flash",
                    "messages": messages,
                    "temperature": 0.45,
                    "max_tokens": 1400,
                    "response_format": {"type": "json_object"},
                },
            )
            res.raise_for_status()
            return _parse_answer(res.json()["choices"][0]["message"]["content"])

        if prov == "gemini":
            primary = os.getenv("GEMINI_CHAT_MODEL") or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
            api_key = os.environ["GEMINI_API_KEY"].strip()
            models_to_try = list(dict.fromkeys([*vision.gemini_model_chain(primary), *(await vision.discover_gemini_models(api_key))]))
            sys_text = messages[0]["content"]
            contents = [
                {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages[1:]
            ]
            last_err = None
            for idx, model in enumerate(models_to_try):
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                try:
                    res = await client.post(
                        url,
                        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()},
                        json={
                            "systemInstruction": {"parts": [{"text": sys_text}]},
                            "contents": contents,
                            "generationConfig": {
                                "temperature": 0.4,
                                "maxOutputTokens": 2048,
                                "responseMimeType": "application/json",
                                **({"thinkingConfig": {"thinkingBudget": 0}} if "2.5" in model else {}),
                            },
                        },
                    )
                except (httpx.TimeoutException, httpx.ConnectError) as exc:
                    logger.warning("Gemini chat %s timeout/connect error: %s", model, exc)
                    last_err = HTTPException(503, "Koneksi ke Gemini timeout.")
                    if idx < len(models_to_try) - 1:
                        await asyncio.sleep(0.25)
                    continue
                if res.status_code in (404, 429, 500, 502, 503, 504):
                    logger.warning("Gemini chat model %s returned %s, trying fallback", model, res.status_code)
                    last_err = HTTPException(429 if res.status_code == 429 else 503, f"Gemini HTTP {res.status_code}")
                    if idx < len(models_to_try) - 1:
                        await asyncio.sleep(0.25)
                    continue
                if not res.is_success:
                    logger.warning("Gemini chat HTTP %s on %s: %s", res.status_code, model, res.text[:200])
                res.raise_for_status()
                text_out = vision._extract_gemini_text(res.json())
                return _parse_answer(text_out)
            raise last_err or HTTPException(503, "Model Gemini tidak tersedia.")

        res = await client.post(
            os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/chat",
            json={
                "model": os.getenv("OLLAMA_CHAT_MODEL") or vision.model_name("ollama"),
                "messages": messages,
                "stream": False,
                "format": Answer.model_json_schema(),
            },
        )
        res.raise_for_status()
        return _parse_answer(res.json()["message"]["content"])


ID_LANG_WORDS = {
    "apa", "apakah", "bagaimana", "gimana", "kenapa", "mengapa", "berapa", "dimana", "kapan", "siapa",
    "saya", "aku", "gue", "gw", "kamu", "anda", "kita", "kami", "yang", "untuk", "buat", "dengan", "dari",
    "tidak", "gak", "ga", "nggak", "bukan", "bisa", "boleh", "mau", "ingin", "tolong", "kasih", "beri",
    "rekomendasi", "saran", "makan", "makanan", "sarapan", "siang", "malam", "camilan", "ngemil", "minum",
    "air", "nasi", "ayam", "telur", "tempe", "tahu", "sayur", "buah", "kalori", "lemak", "karbo",
    "karbohidrat", "serat", "gula", "berat", "badan", "turun", "turunkan", "naik", "naikkan", "olahraga",
    "latihan", "otot", "rumah", "sehat", "hari", "ini", "dong", "nih", "ya", "yah", "yuk", "halo", "hai",
    "makasih", "terima", "resep", "lauk", "porsi", "tubuh", "bagus", "baik", "kalau", "kalo", "jika",
    "atau", "tapi", "tetapi", "sudah", "udah", "belum", "lagi", "banget", "sangat", "cukup", "kurang", "lebih",
    "gerakan", "kardio", "lari", "bakar", "gizi", "menu", "sore", "pagi", "kabar", "kabarmu", "capek",
}
EN_LANG_WORDS = {
    "what", "whats", "how", "hows", "why", "when", "where", "who", "which", "should", "could", "would",
    "can", "will", "please", "give", "recommend", "suggest", "idea", "ideas", "meal", "meals", "food",
    "foods", "eat", "eating", "breakfast", "lunch", "dinner", "snack", "drink", "water", "rice", "chicken",
    "egg", "eggs", "healthy", "calories", "calorie", "carbs", "carbohydrate", "fat", "fiber", "fibre",
    "sugar", "weight", "lose", "loss", "gain", "build", "muscle", "workout", "workouts", "exercise",
    "exercises", "home", "gym", "today", "daily", "target", "goal", "recipe", "recipes", "portion", "grams",
    "about", "with", "for", "from", "the", "is", "are", "my", "me", "i", "you", "your", "hello", "hi", "hey",
    "thanks", "thank", "good", "best", "much", "many", "need", "want", "help", "routine", "macros", "high",
}


def detect_reply_language(question: str, default_lang: str = "id") -> str:
    """Follow UI default language, but reactively switch when the user writes in Indonesian or English."""
    tokens = re.findall(r"[a-z]+", (question or "").casefold())
    if not tokens:
        return default_lang
    id_score = sum(1 for t in tokens if t in ID_LANG_WORDS)
    en_score = sum(1 for t in tokens if t in EN_LANG_WORDS)
    if id_score > en_score:
        return "id"
    if en_score > id_score:
        return "en"
    return default_lang



@router.post("/chat")
async def chat(body: Question, user=Depends(auth.current)):
    message = " ".join(body.question.casefold().split())
    message = " ".join(re.sub(r"[.!…,?]+", " ", message).split())
    reply_lang = detect_reply_language(body.question, body.language)

    quick = (
        ({"halo", "hai", "hei"}, "Halo! Ada yang ingin kamu tanyakan soal gizi, menu makan, atau olahraga hari ini?"),
        ({"hi", "hello", "hey"}, "Hi! What would you like to ask about nutrition, meals, or workouts today?"),
        ({"terima kasih", "terima kasih banyak", "makasih", "makasih ya"}, "Sama-sama! Senang bisa membantu."),
        ({"thanks", "thank you"}, "You're welcome! Happy to help."),
        ({"sampai jumpa", "dadah"}, "Sampai jumpa!"),
        ({"bye", "goodbye"}, "See you!"),
    )
    for phrases, reply_txt in quick:
        if message in phrases:
            return {"text": reply_txt, "sources": [], "mode": "conversation"}

    q_lower = body.question.casefold()
    wants_menu = any(k in q_lower for k in MENU_KEYWORDS)
    wants_workout = any(k in q_lower for k in WORKOUT_KEYWORDS)

    ctx = _daily_context(user) if body.include_context else None
    menu_meal, menu_items = _menu_suggestions(user, body.question, reply_lang) if wants_menu else ("lunch", [])
    workout_plan = _workout_suggestions(user, body.question, reply_lang) if wants_workout else None

    providers = vision.configured_providers()
    if not providers:
        return _offline_fallback(user, body.question, reply_lang, ctx, wants_menu, wants_workout)

    prompt = """You are VibeFuel, a warm, responsive, interactive Nutrition, Fitness & Wellness Coach.

Language rule (VERY IMPORTANT):
- Always mirror the exact language of the user's latest message: if the user asks in Indonesian, reply naturally in Indonesian even when the app's default UI language is English; if the user asks in English, reply naturally in English even when the app's default UI language is Indonesian.
- Only use the app's default UI language when the user's message is language-neutral or ambiguous.

Scope & behavior:
- Answer ANY question related to nutrition, food, calories, macronutrients (carbs, protein, fat, fiber, sugar, sodium), hydration, meal planning, body composition, exercise/workouts, recovery, sleep, and general healthy lifestyle using sound, evidence-based nutrition and sports science.
- Respond warmly and naturally to friendly greetings or casual check-ins (e.g., "apa kabar", "how are you", "lagi capek", "bingung mulai dari mana"), then gently invite a nutrition/workout topic.
- If the user asks something completely unrelated to health, nutrition, or fitness (e.g., coding, politics, celebrity gossip, math homework), politely decline in 1–2 friendly sentences and remind them you focus on nutrition, fitness, and wellness.
- Do not diagnose medical conditions, prescribe medication, or recommend extreme/unsafe diets; advise consulting a doctor or registered dietitian for clinical/medical concerns.
- When `user_journal_summary` is provided, personalize your advice to their actual logged foods today (`logged_foods_today`), remaining calories, macros, all 10 micronutrients, hydration (`water_ml`/`water_target_ml`), and total active burn (`activity_today.total_kcal` = `activity_kcal` from workouts + `steps_kcal` from daily steps, plus wearable sleep/RHR/HRV). Explain "kkal aktif" (net active calories above resting BMR) clearly if asked, and give concise, concrete, immediately actionable numbers without filler.
- When `recommended_menus` is provided, feature 2–3 concrete dishes from it with their calories, macros, and ingredients.
- When `recommended_workouts` is provided, feature concrete exercises from it with sets/reps and brief step-by-step form tips.

Output format:
Return ONLY valid JSON: {"text": "your concise, helpful conversational reply without markdown links", "sources": ["optional list of relevant evidence keys from: protein, training, diet, energy, intake, photo, activity, menu, compendium, acsm"]}.
"""
    sys_parts = [
        prompt,
        "Default UI language: " + ("English" if body.language == "en" else "Indonesian"),
        "Detected user message language: " + ("English" if reply_lang == "en" else "Indonesian"),
    ]
    if ctx:
        if not ctx.get("activity_today") and body.activity_summary and isinstance(body.activity_summary, dict):
            ctx["activity_today"] = body.activity_summary
        sys_parts.append("user_journal_summary: " + json.dumps(ctx))
    if menu_items:
        compact_menus = [
            {
                "title": r["title"],
                "meal": menu_meal,
                "calories": round(r["totals"]["calories"]),
                "protein_g": round(r["totals"]["protein_g"], 1),
                "carbs_g": round(r["totals"]["carbs_g"], 1),
                "fat_g": round(r["totals"]["fat_g"], 1),
                "ingredients": [f"{i['food']['name']} {round(i['grams'])}g" for i in r["ingredients"]],
            }
            for r in menu_items
        ]
        sys_parts.append("recommended_menus: " + json.dumps(compact_menus))
    if workout_plan:
        compact_wo = {
            "title": workout_plan["title"],
            "weekly_cardio_min": workout_plan["weekly_cardio_min"],
            "strength_days": workout_plan["strength_days"],
            "daily_steps": workout_plan["daily_steps"],
            "sessions": [
                {
                    "name": s["name"],
                    "frequency": s["frequency"],
                    "duration_min": s["duration_min"],
                    "estimated_kcal": s["estimated_kcal"],
                    "exercises": [{"name": ex["name"], "sets_reps": ex["sets_reps"], "tutorial": ex["tutorial"]} for ex in s["exercises"]],
                }
                for s in workout_plan["sessions"]
            ],
        }
        sys_parts.append("recommended_workouts: " + json.dumps(compact_wo))

    messages = [
        {"role": "system", "content": "\n".join(sys_parts)},
        *[m.model_dump() for m in body.history],
        {"role": "user", "content": body.question},
    ]

    answer = None
    for prov in providers:
        try:
            answer = await _call_chat_provider(prov, messages)
            break
        except Exception as exc:
            logger.warning("Chat provider %s failed: %s", prov, exc)
            continue

    if answer is None:
        return _offline_fallback(user, body.question, reply_lang, ctx, wants_menu, wants_workout)

    out_sources = [{"name": EVIDENCE[k][0], "url": EVIDENCE[k][1]} for k in dict.fromkeys(answer.sources) if k in EVIDENCE and EVIDENCE[k][1]]
    if wants_menu and menu_items:
        for r in menu_items[:2]:
            q_yt = quote_plus(("recipe " if reply_lang == "en" else "resep ") + r["title"])
            out_sources.append({"name": f"YouTube: {r['title']}", "url": f"https://www.youtube.com/results?search_query={q_yt}"})
    if wants_workout and workout_plan and workout_plan["sessions"]:
        for ex in workout_plan["sessions"][0]["exercises"][:2]:
            out_sources.append({"name": f"YouTube: {ex['name']}", "url": ex["youtube_url"]})

    return {
        "text": answer.text,
        "sources": out_sources[:5],
        "used_context": bool(ctx),
    }
