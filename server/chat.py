"""Conversational nutrition, menu, and workout assistant grounded in server-owned evidence."""
import json
import os
import re
from urllib.parse import quote_plus
from typing import Literal
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from . import auth, recipes, vision, workouts
from .db import db
from .models import Biometrics
from .nutrition import NUTRIENTS, calculate, today

router = APIRouter()

# Authoritative scientific & guideline evidence keys.
EVIDENCE = {
    "protein": (
        "EFSA · Dietary Reference Values for protein",
        "https://doi.org/10.2903/j.efsa.2012.2557",
        "Population reference intake for healthy adults: 0.83 g/kg/day. This is a population reference, not an individual prescription.",
    ),
    "training": (
        "Morton et al. · British Journal of Sports Medicine",
        "https://doi.org/10.1136/bjsports-2017-097608",
        "In healthy adults undertaking resistance training, the estimated average breakpoint for extra fat-free mass gains was about 1.6 g total protein/kg/day.",
    ),
    "diet": (
        "WHO · Healthy diet",
        "https://www.who.int/news-room/fact-sheets/detail/healthy-diet",
        "Adults: aim for at least 25 g naturally occurring dietary fibre and 400 g fruit and vegetables per day. Favour whole grains, vegetables, fruits and pulses. Limit free sugars to under 10% of daily energy and salt to under 5 g/day.",
    ),
    "energy": (
        "Hall et al. · The Lancet",
        "https://doi.org/10.1016/S0140-6736(11)60812-X",
        "Changes in body weight depend on energy imbalance over time and changing expenditure. A single day's logged gap from an estimated target alone cannot predict weight change.",
    ),
    "intake": (
        "NHS · Malnutrition",
        "https://www.nhs.uk/conditions/malnutrition/",
        "Persistent inadequate intake can lead to undernutrition. Seek professional assessment for unintentional weight loss or concern about undernutrition.",
    ),
    "photo": (
        "AI for Dietary Assessment Based on Food Images · Scoping Review",
        "https://pubmed.ncbi.nlm.nih.gov/39546777/",
        "Food identification and portion estimation from photos can introduce error. An image is not a precise measurement of weight or nutritional composition.",
    ),
    "activity": (
        "WHO · Physical Activity Guidelines (2020)",
        "https://www.who.int/publications/i/item/9789240015128",
        "Adults aged 18-64 should do at least 150-300 minutes of moderate-intensity aerobic activity per week, plus muscle-strengthening activities on 2 or more days per week.",
    ),
    "menu": (
        "MacroMate · Katalog Gizi TKPI & USDA",
        "https://repository.kemkes.go.id/book/777",
        "Recommended meals are calculated directly from the user's active calorie target and verified TKPI/USDA catalog foods.",
    ),
    "app": (
        "MacroMate",
        "",
        "The journal uses logged portions. The chatbot can recommend meals from the MacroMate catalog and exercises from the MacroMate workout guide, but cannot diagnose illness or prescribe medical diets.",
    ),
}

MENU_KEYWORDS = (
    "menu", "resep", "makan siang", "sarapan", "makan malam", "camilan", "snack",
    "makan apa", "lauk", "sayur", "breakfast", "lunch", "dinner", "recipe", "meal",
    "rekomendasi makan", "ide makan", "saran makan",
)
WORKOUT_KEYWORDS = (
    "olahraga", "latihan", "gerakan", "workout", "exercise", "gym", "kardio", "cardio",
    "lari", "jogging", "push up", "push-up", "squat", "plank", "perut", "otot",
    "stamina", "stretching", "peregangan", "fleksibilitas", "bakar lemak", "di rumah",
    "tanpa alat", "bodyweight", "aktivitas fisik", "fitness",
)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=3000)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=800, pattern=r"\S")
    history: list[Turn] = Field(default_factory=list, max_length=6)
    language: Literal["id", "en"] = "id"
    include_context: bool = False


class Answer(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    sources: list[str] = Field(max_length=9)
    supported: bool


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
            """SELECT t.target_calories, t.carbs_g, t.protein_g, t.fat_g, b.goal_type, b.macro_mode
               FROM daily_targets t JOIN user_biometrics b ON b.id=t.biometric_id
               WHERE t.user_id=? AND t.effective_date<=? ORDER BY t.revision DESC LIMIT 1""",
            (user_id, day),
        )
        if not target:
            return None
        sums = c.one(
            """SELECT COALESCE(SUM(i.calories),0) AS calories, COALESCE(SUM(i.carbs_g),0) AS carbs_g,
                      COALESCE(SUM(i.protein_g),0) AS protein_g, COALESCE(SUM(i.fat_g),0) AS fat_g,
                      COALESCE(SUM(COALESCE(i.fiber_g,0)),0) AS fiber_g
               FROM meal_log_items i JOIN meal_logs m ON m.id=i.meal_log_id
               WHERE m.user_id=? AND m.logged_date=? AND m.status='confirmed'""",
            (user_id, day),
        )
        water = c.one(
            "SELECT COALESCE(SUM(amount_ml),0) AS ml FROM water_logs WHERE user_id=? AND logged_date=?",
            (user_id, day),
        )
    consumed = {k: round(float(sums[k]), 1) for k in (*NUTRIENTS, "fiber_g")}
    remaining = {
        "calories": round(float(target["target_calories"]) - consumed["calories"], 1),
        "carbs_g": round(float(target["carbs_g"]) - consumed["carbs_g"], 1),
        "protein_g": round(float(target["protein_g"]) - consumed["protein_g"], 1),
        "fat_g": round(float(target["fat_g"]) - consumed["fat_g"], 1),
    }
    return {
        "date": day,
        "goal_type": target["goal_type"],
        "target_calories": round(float(target["target_calories"]), 1),
        "consumed": consumed,
        "remaining": remaining,
        "water_ml": int(water["ml"]) if water else 0,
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
    meal_names = {
        "breakfast": ("sarapan", "breakfast"),
        "lunch": ("makan siang", "lunch"),
        "dinner": ("makan malam", "dinner"),
        "snack": ("camilan", "snack"),
    }
    mlabel = meal_names.get(meal, ("makan", "meal"))[1 if en else 0]
    if not items:
        return {
            "text": (
                "Please complete your profile biometrics first so I can calculate personalized meal recommendations."
                if en
                else "Lengkapi data profil & target berat badanmu terlebih dahulu agar saya bisa menghitung rekomendasi menu yang pas."
            ),
            "sources": [],
            "mode": "menu_guide",
        }
    lines = []
    if ctx:
        rem = ctx["remaining"]
        lines.append(
            f"Based on your profile (remaining today: ~{rem['calories']} kcal, protein {rem['protein_g']} g), here are {mlabel} ideas:"
            if en
            else f"Berdasarkan profilmu (sisa target hari ini: ~{rem['calories']} kkal, protein {rem['protein_g']} g), berikut rekomendasi menu {mlabel}:"
        )
    else:
        lines.append(
            f"Here are personalized {mlabel} recommendations tailored to your daily calorie target:"
            if en
            else f"Berikut rekomendasi menu {mlabel} yang sudah disesuaikan dengan target kalorimu:"
        )
    sources = [{"name": EVIDENCE["menu"][0], "url": EVIDENCE["menu"][1]}]
    for idx, r in enumerate(items, 1):
        tot = r["totals"]
        ing_str = ", ".join(f"{i['food']['name']} {round(i['grams'])} g" for i in r["ingredients"])
        lines.append(
            f"{idx}. {r['title']} — {round(tot['calories'])} {'kcal' if en else 'kkal'} "
            f"(Protein {round(tot['protein_g'], 1)} g, {'Carbs' if en else 'Karbo'} {round(tot['carbs_g'], 1)} g, "
            f"{'Fat' if en else 'Lemak'} {round(tot['fat_g'], 1)} g)\n"
            f"   {'Ingredients' if en else 'Bahan'}: {ing_str}"
        )
        q_yt = quote_plus(("recipe " if en else "resep ") + r["title"])
        sources.append({"name": f"YouTube: {r['title']}", "url": f"https://www.youtube.com/results?search_query={q_yt}"})
    lines.append(
        "You can log any of these directly from the Menu tab."
        if en
        else "Kamu juga bisa langsung mencatat resep ini dalam 1 klik lewat tab Menu."
    )
    return {"text": "\n\n".join(lines), "sources": sources[:4], "mode": "menu_guide"}


def _format_workout_fallback(plan: dict | None, lang: str) -> dict:
    en = lang == "en"
    if not plan:
        return {
            "text": (
                "Complete your profile first so I can tailor workout routines to your body goal."
                if en
                else "Lengkapi profil terlebih dahulu agar saya bisa menyesuaikan rekomendasi gerakan olahraga dengan tujuan badanmu."
            ),
            "sources": [],
            "mode": "workout_guide",
        }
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
    lines.append(
        "Open the Workouts tab for full step-by-step tutorials and Google/YouTube links."
        if en
        else "Buka tab Olahraga untuk melihat tutorial lengkap tiap gerakan beserta tautan Google & YouTube."
    )
    return {"text": "\n".join(lines), "sources": sources[:4], "mode": "workout_guide"}


def _reference_reply(user_id: str, question: str, lang: str, ctx: dict | None, wants_menu: bool, wants_workout: bool) -> dict:
    if wants_menu:
        meal, items = _menu_suggestions(user_id, question, lang)
        return _format_menu_fallback(meal, items, ctx, lang)
    if wants_workout:
        plan = _workout_suggestions(user_id, question, lang)
        return _format_workout_fallback(plan, lang)

    q = question.casefold()
    en = lang == "en"
    if ctx and any(w in q for w in ("sisa", "remaining", "hari ini", "today", "kurang", "target")):
        rem = ctx["remaining"]
        text = (
            f"Today's remaining estimate: {rem['calories']} kcal (protein {rem['protein_g']} g, carbs {rem['carbs_g']} g, fat {rem['fat_g']} g), "
            f"with {ctx['water_ml']} ml water logged. Prioritize vegetables, whole grains, and lean protein."
            if en
            else f"Perkiraan sisa target hari ini: {rem['calories']} kkal (protein {rem['protein_g']} g, karbo {rem['carbs_g']} g, lemak {rem['fat_g']} g), "
            f"serta air minum tercatat {ctx['water_ml']} ml. Utamakan sayur, protein tanpa lemak, dan karbohidrat utuh."
        )
        return {"text": text, "sources": [{"name": EVIDENCE["diet"][0], "url": EVIDENCE["diet"][1]}], "mode": "reference_fallback"}
    if any(w in q for w in ("protein", "otot", "muscle")):
        keys = ["protein", "training"]
        text = (
            "EFSA sets a general population reference of 0.83 g protein/kg/day for healthy adults, while resistance-training studies report benefits leveling off around 1.6 g/kg/day."
            if en
            else "EFSA menetapkan rujukan umum 0,83 g protein/kg BB/hari untuk dewasa sehat, sedangkan studi latihan beban melaporkan manfaat tambahan mulai mendatar di sekitar 1,6 g/kg BB/hari."
        )
    elif any(w in q for w in ("serat", "sayur", "fiber", "buah", "gula", "garam")):
        keys = ["diet"]
        text = (
            "WHO recommends at least 25 g of naturally occurring dietary fibre and 400 g of fruits and vegetables per day, keeping free sugars under 10% of energy and salt under 5 g/day."
            if en
            else "WHO menganjurkan minimal 25 g serat pangan alami dan 400 g sayur serta buah per hari, membatasi gula bebas di bawah 10% energi dan garam di bawah 5 g/hari."
        )
    else:
        keys = ["energy", "app"]
        text = (
            "Ask me about daily nutrition, meal recommendations (e.g., 'lunch ideas'), or workout movements (e.g., 'home workout for fat loss')."
            if en
            else "Kamu bisa menanyakan info gizi, rekomendasi menu makan (misal: 'rekomendasi menu makan siang'), atau gerakan olahraga (misal: 'gerakan olahraga di rumah untuk menurunkan berat badan')."
        )
    return {
        "text": text,
        "sources": [{"name": EVIDENCE[k][0], "url": EVIDENCE[k][1]} for k in keys if EVIDENCE[k][1]],
        "mode": "reference_fallback",
    }


async def _call_chat_provider(prov: str, messages: list[dict]) -> Answer:
    async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=5), trust_env=(prov != "ollama")) as client:
        if prov == "groq":
            res = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
                json={
                    "model": os.getenv("GROQ_CHAT_MODEL") or vision.model_name("groq"),
                    "messages": messages,
                    "temperature": 0.25,
                    "max_completion_tokens": 1200,
                    "response_format": {"type": "json_object"},
                },
            )
            if res.status_code == 429:
                raise HTTPException(429, "Kuota penyedia chat tercapai.")
            res.raise_for_status()
            return Answer.model_validate_json(res.json()["choices"][0]["message"]["content"])

        if prov == "gemini":
            primary_model = os.getenv("GEMINI_CHAT_MODEL") or vision.model_name("gemini")
            models_to_try = list(dict.fromkeys([primary_model, "gemini-2.5-flash", "gemini-2.0-flash"]))
            sys_text = messages[0]["content"]
            contents = [
                {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages[1:]
            ]
            last_err = None
            for model in models_to_try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                res = await client.post(
                    url,
                    headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()},
                    json={
                        "systemInstruction": {"parts": [{"text": sys_text}]},
                        "contents": contents,
                        "generationConfig": {"temperature": 0.25, "responseMimeType": "application/json"},
                    },
                )
                if res.status_code == 404:
                    last_err = HTTPException(503, f"Model {model} tidak tersedia.")
                    continue
                if res.status_code == 429:
                    raise HTTPException(429, "Kuota Gemini tercapai.")
                res.raise_for_status()
                return Answer.model_validate_json(res.json()["candidates"][0]["content"]["parts"][0]["text"])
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
        return Answer.model_validate_json(res.json()["message"]["content"])


@router.post("/chat")
async def chat(body: Question, user=Depends(auth.current)):
    message = " ".join(body.question.casefold().split())
    message = " ".join(re.sub(r"[.!…,?]+", " ", message).split())

    replies = (
        (
            {"halo", "hai", "hei", "hi", "hello", "hey"},
            "Halo! Kamu bisa tanya soal gizi, minta rekomendasi menu makan, atau tanya gerakan olahraga sesuai tujuanmu.",
            "Hi! Ask me about nutrition, meal recommendations, or workout movements tailored to your goal.",
        ),
        (
            {
                "terima kasih", "terima kasih banyak", "makasih", "makasih ya",
                "baik terima kasih", "oke terima kasih", "oke makasih",
                "thanks", "thank you", "thanks a lot",
            },
            "Sama-sama! Senang bisa membantu.",
            "You're welcome! Happy to help.",
        ),
        (
            {
                "baik", "baiklah", "baik kak", "oke", "oke kak", "ok", "sip",
                "siap", "paham", "sudah paham", "mengerti", "okay", "got it",
                "understood",
            },
            "Sip! Kalau mau cari ide menu atau gerakan olahraga lainnya, langsung tanyakan saja.",
            "Sounds good! Let me know if you want more meal ideas or workout tips.",
        ),
        (
            {"sampai jumpa", "dadah", "bye", "goodbye", "see you"},
            "Sampai jumpa!",
            "See you!",
        ),
    )

    for phrases, indonesian, english in replies:
        if message in phrases:
            return {
                "text": english if body.language == "en" else indonesian,
                "sources": [],
                "mode": "conversation",
            }

    q_lower = body.question.casefold()
    wants_menu = any(k in q_lower for k in MENU_KEYWORDS)
    wants_workout = any(k in q_lower for k in WORKOUT_KEYWORDS)

    ctx = _daily_context(user) if body.include_context else None
    menu_meal, menu_items = _menu_suggestions(user, body.question, body.language) if wants_menu else ("lunch", [])
    workout_plan = _workout_suggestions(user, body.question, body.language) if wants_workout else None

    providers = vision.configured_providers()
    if not providers:
        return _reference_reply(user, body.question, body.language, ctx, wants_menu, wants_workout)

    prompt = """Answer the latest question directly, warmly, and practically in the requested language.
You are the MacroMate Nutrition & Workout Coach.
Use ONLY the server-provided Evidence, user_journal_summary (if present), recommended_menus (if present), and recommended_workouts (if present) for factual claims, calories, macros, meal ideas, and workout movements.
- When the user asks for meal/menu recommendations and recommended_menus is provided: present 2-3 specific dishes from recommended_menus with their exact calories, protein/carbs/fat, and key ingredients, tailored to their remaining calories if user_journal_summary is present, and cite "menu" (and "diet" if relevant).
- When the user asks for exercise/workout recommendations and recommended_workouts is provided: present concrete exercises from recommended_workouts with sets/reps, brief step-by-step form cues, and safety tips, and cite "activity".
- Do not diagnose illness, prescribe medication, or recommend extreme diets.
Return JSON {text: string, sources: array of supporting evidence keys, supported: boolean}.
Set supported=true whenever the question is answered by Evidence, recommended_menus, recommended_workouts, or user_journal_summary.
No Markdown links in text; return valid keys from Evidence in sources.
"""
    notes = {key: row[2] for key, row in EVIDENCE.items()}
    sys_parts = [prompt, "Evidence: " + json.dumps(notes), "Language: " + body.language]
    if ctx:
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
                    "exercises": [
                        {"name": ex["name"], "sets_reps": ex["sets_reps"], "tutorial": ex["tutorial"]}
                        for ex in s["exercises"]
                    ],
                }
                for s in workout_plan["sessions"]
            ],
            "safety_notes": workout_plan["safety_notes"][:2],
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
        except (HTTPException, httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            continue

    if answer is None:
        return _reference_reply(user, body.question, body.language, ctx, wants_menu, wants_workout)

    if not answer.supported or not answer.sources or any(k not in EVIDENCE for k in answer.sources):
        if wants_menu or wants_workout:
            return _reference_reply(user, body.question, body.language, ctx, wants_menu, wants_workout)
        return {
            "text": (
                "Rujukan saya belum cukup untuk menjawab pertanyaan ini secara tepercaya. Untuk kebutuhan medis pribadi, konsultasikan dengan tenaga kesehatan."
                if body.language == "id"
                else "My sources are insufficient to answer this reliably. For personal medical needs, consult a healthcare professional."
            ),
            "sources": [],
        }

    out_sources = [{"name": EVIDENCE[k][0], "url": EVIDENCE[k][1]} for k in dict.fromkeys(answer.sources) if EVIDENCE[k][1]]
    if wants_menu and menu_items:
        for r in menu_items[:2]:
            q_yt = quote_plus(("recipe " if body.language == "en" else "resep ") + r["title"])
            out_sources.append({"name": f"YouTube: {r['title']}", "url": f"https://www.youtube.com/results?search_query={q_yt}"})
    if wants_workout and workout_plan and workout_plan["sessions"]:
        for ex in workout_plan["sessions"][0]["exercises"][:2]:
            out_sources.append({"name": f"YouTube: {ex['name']}", "url": ex["youtube_url"]})

    return {
        "text": answer.text,
        "sources": out_sources[:5],
        "used_context": bool(ctx),
    }
