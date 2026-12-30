import csv
import io
import asyncio
import json
import os
import re
from contextlib import asynccontextmanager
from uuid import uuid5, NAMESPACE_URL
from datetime import date, datetime, timedelta
from typing import Literal
import httpx
from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response
from . import auth, barcodes, catalog, food_i18n, presets, vision, reference, local_names, recipes, workouts
from .db import HOSTED, close_pool, db, init, uid, ROOT
from .models import (
    BarcodeFoodCreate,
    Biometrics,
    DuplicateMeal,
    Food,
    Meal,
    MealTemplateCreate,
    MealType,
    ProfileEdit,
    CopyYesterdayMeal,
    PresetMealCreate,
    QuickMeal,
    ReminderSettings,
    WaterEntry,
    WeightLog,
)
from .nutrition import calculate, today, NUTRIENTS, REFERENCES, WIB
from .micronutrients import MICRO_FIELDS, sum_daily_micronutrients


@asynccontextmanager
async def lifespan(app):
    init()
    try:
        yield
    finally:
        close_pool()


app = FastAPI(
    title="VibeFuel • API jurnal gizi",
    version="5.7.1",
    lifespan=lifespan,
    docs_url=None if HOSTED else "/docs",
    redoc_url=None if HOSTED else "/redoc",
    openapi_url=None if HOSTED else "/openapi.json",
)
app.add_middleware(GZipMiddleware, minimum_size=500)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; script-src 'self' 'sha256-2KZU1FUF4CU8GuFsBZyx9xAwKU2OESuoApMACBPoc18='; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: blob: https://images.unsplash.com; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
    if HOSTED:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    path = request.url.path
    if path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    elif path.startswith("/vendor/") or path.endswith(".svg") or ("v" in request.query_params and path.endswith((".js", ".css"))):
        response.headers.setdefault("Cache-Control", "public, max-age=31536000, immutable")
    elif path in ("/", "/index.html"):
        response.headers.setdefault("Cache-Control", "no-store, no-cache, must-revalidate")
    return response


api = APIRouter(prefix="/api/v1")
api.include_router(auth.router)
from .chat import router as chat_router
api.include_router(chat_router)
from .activities import router as activities_router, get_day_activity_summary
api.include_router(activities_router)
from .strava import router as strava_router
api.include_router(strava_router)
user_dep = Depends(auth.current)


def request_lang(request: Request, language: str | None = Query(None)) -> str:
    raw = (language or request.headers.get("x-macromate-lang") or request.headers.get("accept-language") or "id").strip().lower()
    return "id" if raw.startswith("id") else "en"


lang_dep = Depends(request_lang)


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


def checked_day(day):
    if day > today():
        raise HTTPException(422, "Tanggal pencatatan belum tiba.")
    return str(day)


def target_view(row):
    if not row:
        return None
    return dict(
        target_id=row["id"],
        age_calculated=row["age_calculated"],
        effective_date=row["effective_date"],
        age_guardrail_warning=None,
        energy={k: row[k] for k in ("bmr_kcal", "tdee_kcal", "target_calories", "activity_multiplier")},
        macronutrients={k: row[k] for k in NUTRIENTS[1:]},
        scientific_metadata=dict(
            accuracy_label="Berbasis Jurnal Ilmiah",
            bmr_formula=row["bmr_formula_ref"],
            macro_standard=row["macro_standard_ref"],
            dois=json.loads(row["scientific_dois"]),
        ),
    )


@api.get("/profile")
def profile(user=user_dep):
    with db() as c:
        return dict(
            scan_provider=vision.provider(),
            user=c.one("SELECT email,birth_date,gender,display_name FROM users WHERE id=?", (user,)),
            biometrics=c.one(
                """SELECT b.* FROM user_biometrics b JOIN daily_targets t
                   ON t.biometric_id=b.id WHERE t.user_id=? AND t.is_active=1""",
                (user,),
            ),
        )


@api.post("/biometrics", status_code=201)
def biometrics(body: Biometrics, user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        return save_target(c, user, body)


@api.put("/profile")
def edit_profile(body: ProfileEdit, user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        c.run(
            "UPDATE users SET display_name=?,birth_date=?,gender=? WHERE id=?",
            (body.display_name, str(body.birth_date), body.gender, user),
        )
        bio = Biometrics(**body.model_dump(include=set(Biometrics.model_fields)))
        return save_target(c, user, bio)


def save_target(c, user, body):
    person = c.one("SELECT gender,birth_date FROM users WHERE id=?", (user,))
    day = today()
    out = calculate(person, body, day)
    bid, tid = uid(), uid()
    c.run(
        """INSERT INTO user_biometrics(id,user_id,weight_kg,height_cm,activity_level,goal_type,macro_mode,target_weight_kg)
           VALUES(?,?,?,?,?,?,?,?)""",
        (bid, user, body.weight_kg, body.height_cm, body.activity_level, body.goal_type, body.macro_mode, body.target_weight_kg),
    )
    revision = c.one("SELECT COALESCE(MAX(revision),0)+1 AS n FROM daily_targets WHERE user_id=?", (user,))["n"]
    c.run("UPDATE daily_targets SET is_active=0 WHERE user_id=? AND is_active=1", (user,))
    record = dict(
        id=tid,
        user_id=user,
        biometric_id=bid,
        effective_date=str(day),
        revision=revision,
        is_active=1,
        **out,
    )
    record["scientific_dois"] = json.dumps(out["scientific_dois"])
    c.run(
        f"INSERT INTO daily_targets({','.join(record)}) VALUES({','.join('?' for _ in record)})",
        tuple(record.values()),
    )
    return target_view(record)


@api.get("/targets/active")
def active(user=user_dep):
    with db() as c:
        return target_view(c.one("SELECT * FROM daily_targets WHERE user_id=? AND is_active=1", (user,)))


@api.get("/references/scientific")
def references(user=user_dep):
    return [dict(author=a, topic=t, url="https://doi.org/" + d) for a, t, d in REFERENCES]


@api.get("/workouts/recommendations")
def workout_recommendations(
    goal: Literal["lose", "maintain", "gain", "stamina", "flexibility", "home"] | None = None,
    q: str = Query("", max_length=120),
    language: Literal["id", "en"] = "id",
    user=user_dep,
):
    with db() as c:
        prof = c.one(
            """SELECT b.*, u.birth_date, u.gender FROM daily_targets t
               JOIN user_biometrics b ON b.id=t.biometric_id JOIN users u ON u.id=t.user_id
               WHERE t.user_id=? AND t.is_active=1""",
            (user,),
        )
    if not prof:
        raise HTTPException(409, "Lengkapi profil untuk mendapatkan saran olahraga.")
    return workouts.recommend_workouts(prof, language, goal_override=goal, query=q)


@api.get("/weight/history")
def weight_history(user=user_dep):
    with db() as c:
        rows = c.all(
            """SELECT id, weight_kg, target_weight_kg, recorded_at FROM user_biometrics
               WHERE user_id=? ORDER BY recorded_at ASC, id ASC""",
            (user,),
        )
    if not rows:
        return {"entries": [], "current_weight_kg": None, "start_weight_kg": None, "target_weight_kg": None, "delta_to_target_kg": None}
    current = float(rows[-1]["weight_kg"])
    start = float(rows[0]["weight_kg"])
    target = rows[-1]["target_weight_kg"]
    if target is None:
        for r in reversed(rows):
            if r["target_weight_kg"] is not None:
                target = r["target_weight_kg"]
                break
    target_val = None if target is None else float(target)
    delta = None if target_val is None else round(current - target_val, 1)
    entries = [{"date": str(r["recorded_at"])[:10], "weight_kg": round(float(r["weight_kg"]), 1)} for r in rows[-20:]]
    return {
        "entries": entries,
        "current_weight_kg": round(current, 1),
        "start_weight_kg": round(start, 1),
        "target_weight_kg": None if target_val is None else round(target_val, 1),
        "delta_to_target_kg": delta,
    }


@api.post("/weight", status_code=201)
def log_weight(body: WeightLog, user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        active_bio = c.one(
            """SELECT b.* FROM user_biometrics b JOIN daily_targets t
               ON t.biometric_id=b.id WHERE t.user_id=? AND t.is_active=1""",
            (user,),
        )
        if not active_bio:
            raise HTTPException(409, "Lengkapi profil terlebih dahulu sebelum mencatat berat badan.")
        next_target = body.target_weight_kg if body.target_weight_kg is not None else active_bio.get("target_weight_kg")
        bio = Biometrics(
            weight_kg=body.weight_kg,
            height_cm=active_bio["height_cm"],
            activity_level=active_bio["activity_level"],
            goal_type=active_bio["goal_type"],
            macro_mode=active_bio["macro_mode"],
            target_weight_kg=next_target,
        )
        save_target(c, user, bio)
    return weight_history(user)


@api.get("/menu/recommendations")
def menu(
    q: str = Query("", max_length=180),
    goal: Literal["lose", "maintain", "gain"] | None = None,
    meal: MealType = "lunch",
    language: Literal["id", "en"] = "id",
    user=user_dep,
):
    with db() as c:
        prof = c.one(
            """SELECT b.*,u.birth_date,u.gender FROM daily_targets t
               JOIN user_biometrics b ON b.id=t.biometric_id JOIN users u ON u.id=t.user_id
               WHERE t.user_id=? AND t.is_active=1""",
            (user,),
        )
        if not prof:
            raise HTTPException(409, "Lengkapi profil untuk mendapatkan rekomendasi menu.")
        goal, meal, include, exclude, unknown, query = recipes.parse_request(q, goal or prof["goal_type"], meal)
        bio = Biometrics(**{k: prof[k] for k in Biometrics.model_fields}).model_copy(update={"goal_type": goal})
        target = calculate(prof, bio, today())
        result = [] if unknown else recipes.recommend(c, target, meal, include, exclude, query, language)
        return dict(
            goal=goal,
            meal=meal,
            target_kcal=target["target_calories"],
            share=recipes.SHARE[meal],
            recipes=result,
            unknown_terms=sorted(unknown),
        )


@api.get("/foods/search")
def search(q: str = Query("", max_length=100), lang: str = lang_dep, user=user_dep):
    term = q.strip()
    with db() as c:
        rows = c.all(
            """SELECT f.* FROM foods f
               WHERE (f.created_by_user_id IS NULL OR f.created_by_user_id=?)
                 AND NOT (f.source='tkpi_kemenkes' AND f.id IN ('DR007','DR018'))
                 AND NOT EXISTS (
                     SELECT 1 FROM user_hidden_foods h WHERE h.user_id=? AND h.food_id=f.id
                 )""",
            (user, user),
        )
    scored = []
    for row in rows:
        rank = food_i18n.food_search_score(row, term, lang)
        if rank is not None:
            scored.append((rank, food_i18n.localize_food(row, lang)))
    scored.sort(key=lambda pair: pair[0])
    return [item for _, item in scored[:100]]


def _recent_foods_data(c, user: str, lang: str, limit: int = 12):
    since = str(today() - timedelta(days=30))
    rows = c.all(
        """SELECT i.food_id, i.weight_g
           FROM meal_log_items i
           JOIN meal_logs m ON m.id = i.meal_log_id
           WHERE m.user_id = ? AND m.status = 'confirmed'
             AND i.food_id IS NOT NULL AND m.logged_date >= ?
           ORDER BY m.logged_date DESC, m.created_at DESC
           LIMIT 200""",
        (user, since),
    )
    if not rows:
        return []
    counts = {}
    last_weight = {}
    recency = {}
    for idx, r in enumerate(rows):
        fid = r["food_id"]
        counts[fid] = counts.get(fid, 0) + 1
        if fid not in last_weight:
            last_weight[fid] = round(float(r["weight_g"]), 1)
            recency[fid] = idx
    ranked_ids = sorted(
        counts.keys(),
        key=lambda fid: (-(counts[fid] * 2 + max(0, 12 - recency[fid])), recency[fid]),
    )[:limit]
    placeholders = ",".join("?" for _ in ranked_ids)
    food_rows = c.all(
        f"""SELECT f.* FROM foods f
            WHERE f.id IN ({placeholders})
              AND (f.created_by_user_id IS NULL OR f.created_by_user_id=?)
              AND NOT EXISTS (
                  SELECT 1 FROM user_hidden_foods h WHERE h.user_id=? AND h.food_id=f.id
              )""",
        (*ranked_ids, user, user),
    )
    by_id = {r["id"]: r for r in food_rows}
    result = []
    for fid in ranked_ids:
        row = by_id.get(fid)
        if not row:
            continue
        loc = food_i18n.localize_food(row, lang)
        loc["last_weight_g"] = last_weight[fid]
        loc["log_count"] = counts[fid]
        result.append(loc)
    return result


@api.get("/foods/catalog")
def food_catalog(lang: str = lang_dep, user=user_dep):
    with db() as c:
        rows = c.all(
            """SELECT f.* FROM foods f
               WHERE (f.created_by_user_id IS NULL OR f.created_by_user_id=?)
                 AND NOT (f.source='tkpi_kemenkes' AND f.id IN ('DR007','DR018'))
                 AND NOT EXISTS (
                     SELECT 1 FROM user_hidden_foods h WHERE h.user_id=? AND h.food_id=f.id
                 )""",
            (user, user),
        )
    other_lang = "id" if lang == "en" else "en"
    items = []
    for row in rows:
        loc = food_i18n.localize_food(row, lang)
        alt_name = food_i18n.localize_food(row, other_lang).get("name", "")
        items.append({
            "id": loc["id"],
            "name": loc["name"],
            "alt_name": alt_name if alt_name != loc["name"] else "",
            "source": loc["source"],
            "calories": loc["calories"],
            "carbs_g": loc["carbs_g"],
            "protein_g": loc["protein_g"],
            "fat_g": loc["fat_g"],
            "fiber_g": loc["fiber_g"],
        })
    items.sort(key=lambda r: (r["name"] or "").casefold())
    return {"version": f"v3.6-{lang}-{len(items)}", "lang": lang, "items": items}


@api.get("/foods/recent")
def recent_foods(lang: str = lang_dep, user=user_dep):
    with db() as c:
        return _recent_foods_data(c, user, lang)


@api.get("/foods/hidden")
def list_hidden_foods(lang: str = lang_dep, user=user_dep):
    with db() as c:
        rows = c.all(
            """SELECT f.* FROM foods f JOIN user_hidden_foods h ON h.food_id=f.id
               WHERE h.user_id=? ORDER BY f.name""",
            (user,),
        )
    localized = [food_i18n.localize_food(r, lang) for r in rows]
    localized.sort(key=lambda r: (r.get("name") or "").casefold())
    return localized


@api.delete("/foods/{fid}")
def delete_food(fid: str, user=user_dep):
    with db(True) as c:
        food = c.one(
            "SELECT id, created_by_user_id FROM foods WHERE id=? AND (created_by_user_id IS NULL OR created_by_user_id=?)",
            (fid, user),
        )
        if not food:
            raise HTTPException(404, "Makanan tidak ditemukan di katalog.")
        if food["created_by_user_id"] == user:
            c.run("UPDATE meal_log_items SET food_id=NULL WHERE food_id=?", (fid,))
            c.run("DELETE FROM foods WHERE id=? AND created_by_user_id=?", (fid, user))
            return {"ok": True, "mode": "deleted"}
        # Built-in catalog item: hide per-user so other accounts remain unaffected.
        c.run(
            "INSERT INTO user_hidden_foods(user_id, food_id) VALUES(?,?) ON CONFLICT(user_id, food_id) DO NOTHING",
            (user, fid),
        )
        return {"ok": True, "mode": "hidden"}


@api.post("/foods/{fid}/restore")
def restore_food(fid: str, user=user_dep):
    with db(True) as c:
        c.run("DELETE FROM user_hidden_foods WHERE user_id=? AND food_id=?", (user, fid))
    return {"ok": True}


async def _resolve_barcode_or_qr(raw_code: str, request: Request, lang: str):
    preferred_lang = (request.headers.get("x-macromate-lang") or lang or "id").strip().lower()
    clean, slug_query = barcodes.extract_barcode_from_raw(raw_code)
    if not clean and slug_query:
        parsed = await barcodes.search_official_off(slug_query, preferred_lang=preferred_lang)
        if parsed:
            clean_key = re.sub(r"[^a-z0-9]+", "-", slug_query.lower()).strip("-")[:32] or "qr"
            fid = f"OFF-QR-{clean_key}"
            row = dict(
                id=fid,
                name=parsed["name"],
                source="openfoodfacts",
                source_ref=slug_query[:80],
                created_by_user_id=None,
                calories=parsed["calories"],
                carbs_g=parsed["carbs_g"],
                protein_g=parsed["protein_g"],
                fat_g=parsed["fat_g"],
                fiber_g=parsed["fiber_g"],
                **{k: parsed.get(k) for k in MICRO_FIELDS},
            )
            with db(True) as c:
                existing = catalog.find_existing_food(c, row["name"], nutrition=row)
                if existing:
                    return food_i18n.localize_food(existing, lang)
                cols = ",".join(row.keys())
                qs = ",".join("?" for _ in row)
                c.run(
                    f"INSERT INTO foods({cols}) VALUES({qs}) ON CONFLICT(id) DO NOTHING",
                    tuple(row.values()),
                )
                return food_i18n.localize_food(c.one("SELECT * FROM foods WHERE id=?", (fid,)) or row, lang)
        raise HTTPException(404, "QR URL tidak berisi kode barcode (GTIN) atau produknya belum ditemukan di database global.")
    if not clean or not 8 <= len(clean) <= 14:
        raise HTTPException(422, "Masukkan 8–14 digit barcode atau URL QR produk (GS1 Digital Link / Open Food Facts).")
    variants = barcodes._barcode_variants(clean)
    with db() as c:
        for variant in variants:
            cached = c.one(
                "SELECT * FROM foods WHERE source_ref=? AND source IN ('openfoodfacts','barcode_catalog','usda','tkpi_kemenkes') AND created_by_user_id IS NULL",
                (variant,),
            )
            if cached:
                return food_i18n.localize_food(cached, lang)
    parsed = await barcodes.fetch_barcode_external(clean, preferred_lang=preferred_lang)
    if not parsed:
        raise HTTPException(404, "Produk barcode belum ada di database lokal maupun global. Kamu bisa menambahkannya ke katalog bersama.")
    src_name = parsed.get("source_override") or "openfoodfacts"
    fid = f"USDA-BC-{clean}" if src_name == "usda" else f"OFF-{clean}"
    row = dict(
        id=fid,
        name=parsed["name"],
        source=src_name,
        source_ref=clean,
        created_by_user_id=None,
        calories=parsed["calories"],
        carbs_g=parsed["carbs_g"],
        protein_g=parsed["protein_g"],
        fat_g=parsed["fat_g"],
        fiber_g=parsed["fiber_g"],
        **{k: parsed.get(k) for k in MICRO_FIELDS},
    )
    with db(True) as c:
        existing = catalog.find_existing_food(c, row["name"], nutrition=row)
        if existing:
            return food_i18n.localize_food(existing, lang)
        cols = ",".join(row.keys())
        qs = ",".join("?" for _ in row)
        c.run(
            f"INSERT INTO foods({cols}) VALUES({qs}) ON CONFLICT(id) DO NOTHING",
            tuple(row.values()),
        )
        return food_i18n.localize_food(c.one("SELECT * FROM foods WHERE id=?", (fid,)) or row, lang)


@api.get("/foods/barcode")
async def lookup_barcode_query(request: Request, code: str = Query(..., max_length=512), lang: str = lang_dep, user=user_dep):
    return await _resolve_barcode_or_qr(code, request, lang)


@api.get("/foods/barcode/{code:path}")
async def lookup_barcode(code: str, request: Request, lang: str = lang_dep, user=user_dep):
    return await _resolve_barcode_or_qr(code, request, lang)


@api.post("/foods/barcode", status_code=201)
def register_barcode_food(body: BarcodeFoodCreate, user=user_dep):
    extracted, _ = barcodes.extract_barcode_from_raw(body.code)
    clean = extracted or re.sub(r"\D", "", body.code)
    if not 8 <= len(clean) <= 14:
        raise HTTPException(422, "Kode barcode harus terdiri dari 8–14 digit angka.")
    try:
        catalog.validate_nutrition_plausibility(
            body.calories, body.carbs_g, body.protein_g, body.fat_g, body.fiber_g
        )
    except ValueError as err:
        raise HTTPException(422, str(err))
    fid = f"OFF-{clean}"
    with db(True) as c:
        existing_code = c.one("SELECT * FROM foods WHERE source_ref=? AND created_by_user_id IS NULL", (clean,))
        if existing_code:
            return existing_code
        existing_name = catalog.find_existing_food(c, body.name, nutrition={"calories": body.calories, "carbs_g": body.carbs_g, "protein_g": body.protein_g, "fat_g": body.fat_g})
        if existing_name:
            raise HTTPException(409, f"Makanan '{existing_name['name']}' sudah tersedia di katalog.")
        row = dict(
            id=fid,
            name=body.name.strip(),
            source="openfoodfacts",
            source_ref=clean,
            created_by_user_id=None,
            calories=body.calories,
            carbs_g=body.carbs_g,
            protein_g=body.protein_g,
            fat_g=body.fat_g,
            fiber_g=body.fiber_g,
        )
        c.run(
            """INSERT INTO foods(id,name,source,source_ref,created_by_user_id,calories,carbs_g,protein_g,fat_g,fiber_g)
               VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
            tuple(row.values()),
        )
        return c.one("SELECT * FROM foods WHERE id=?", (fid,)) or row


@api.post("/voice/transcribe")
async def transcribe_voice(
    file: UploadFile = File(...),
    language: Literal["id", "en"] = Form("id"),
    user=user_dep,
):
    raw = await file.read(2_000_001)
    if not raw or len(raw) > 2_000_000:
        raise HTTPException(422, "Rekaman suara kosong atau melebihi 2 MB.")
    text = await vision.transcribe_audio_async(raw, file.content_type or "audio/webm", language)
    return {"text": text}


@api.get("/foods/reference")
def search_reference(q: str = Query(min_length=1, max_length=160), user=user_dep):
    return reference.search(q)


@api.post("/foods/reference/{fid}")
def import_reference(fid: str, user=user_dep):
    with db(True) as c:
        row = reference.add(c, fid)
        if not row:
            raise HTTPException(404, "Entri USDA tidak ditemukan.")
        return row


@api.post("/foods/custom", status_code=201)
def custom(body: Food, user=user_dep):
    try:
        catalog.validate_nutrition_plausibility(
            body.calories, body.carbs_g, body.protein_g, body.fat_g, body.fiber_g
        )
    except ValueError as err:
        raise HTTPException(422, str(err))
    with db(True) as c:
        existing = catalog.find_existing_food(c, body.name, nutrition={"calories": body.calories, "carbs_g": body.carbs_g, "protein_g": body.protein_g, "fat_g": body.fat_g})
        if existing:
            raise HTTPException(
                409,
                f"Makanan '{existing['name']}' sudah tersedia di katalog. Gunakan entri yang sudah ada.",
            )
        row = dict(
            id=uid(),
            name=body.name.strip(),
            source="community_catalog",
            source_ref="Kontribusi pengguna",
            created_by_user_id=None,
            **{k: getattr(body, k) for k in NUTRIENTS},
            fiber_g=body.fiber_g,
        )
        c.run(
            """INSERT INTO foods(id,name,source,source_ref,created_by_user_id,calories,carbs_g,protein_g,fat_g,fiber_g)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            tuple(row.values()),
        )
    return row


@api.post("/foods/deduplicate")
def deduplicate_catalog(user=user_dep):
    with db(True) as c:
        return catalog.deduplicate_foods(c)


def meal_header(c, mid, user):
    row = c.one("SELECT * FROM meal_logs WHERE id=? AND user_id=?", (mid, user))
    if not row:
        raise HTTPException(404, "Catatan tidak ditemukan.")
    return row


def refresh_choices(c, choices):
    for item in choices:
        if item.get("food_id"):
            continue
        food = local_names.resolve(c, item["item_name"], item.get("cooking_method", ""))
        if food:
            density = {k: food[k] for k in (*NUTRIENTS, "fiber_g")}
            item.update(
                item_name=food["name"],
                food_id=food["id"],
                per_100g=density,
                data_source_label=food["source"],
                **{k: round(food[k] * item["weight_g"] / 100, 2) for k in NUTRIENTS},
            )
    return choices


def meal_view(c, mid, user, lang: str = "id"):
    row = meal_header(c, mid, user)
    choices = json.loads(row.pop("ai_raw_response") or "[]")
    row["has_photo"] = bool(row.pop("photo_key", None))
    row["meal_log_id"] = row["id"]
    items = c.all("SELECT * FROM meal_log_items WHERE meal_log_id=? ORDER BY id", (mid,))
    row["items"] = [food_i18n.localize_item_name(i, lang) for i in items]
    if row["status"] == "draft":
        detected = [food_i18n.localize_item_name(d, lang) for d in refresh_choices(c, choices)]
        row.update(
            detected_items=detected,
            accuracy_label="Verified nutrition database" if lang == "en" else "Terverifikasi Database Gizi",
            vision_model_used=row["model"],
        )
    return row


def write_items(c, user, mid, body, candidates):
    total = 0
    for item in body.items:
        food_id = item.food_id
        if not food_id and item.candidate is not None and candidates and item.candidate < len(candidates):
            food_id = candidates[item.candidate].get("food_id")
        if not food_id:
            raise HTTPException(422, "Cocokkan bahan dengan katalog sebelum menyimpan.")
        food = c.one(
            "SELECT * FROM foods WHERE id=? AND (created_by_user_id IS NULL OR created_by_user_id=?)",
            (food_id, user),
        )
        if not food and candidates is not None:
            food = reference.add(c, food_id)
        if not food:
            raise HTTPException(422, "Makanan tidak tersedia.")
        name, source = food["name"], food["source"]
        amounts = [round(food[k] * item.weight_g / 100, 3) for k in NUTRIENTS]
        fiber = food.get("fiber_g")
        portion_fiber = None if fiber is None else round(fiber * item.weight_g / 100, 3)
        micro_vals = [
            None if food.get(k) is None else round(float(food[k]) * item.weight_g / 100, 3)
            for k in MICRO_FIELDS
        ]
        micro_cols = ",".join(MICRO_FIELDS)
        micro_qs = ",".join("?" for _ in MICRO_FIELDS)
        c.run(
            f"""INSERT INTO meal_log_items(id,meal_log_id,food_id,item_name,cooking_method,weight_g,
               calories,carbs_g,protein_g,fat_g,data_source_label,fiber_g,{micro_cols})
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,{micro_qs})""",
            (uid(), mid, food_id, name, item.cooking_method, item.weight_g, *amounts, source, portion_fiber, *micro_vals),
        )
        total += amounts[0]
    c.run(
        "UPDATE meal_logs SET status='confirmed',meal_type=?,logged_date=?,total_calories=? WHERE id=?",
        (body.meal_type, checked_day(body.logged_date), round(total, 2), mid),
    )


@api.post("/meals/manual", status_code=201)
def manual(body: Meal, lang: str = lang_dep, user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        mid = str(uuid5(NAMESPACE_URL, f"rasa/manual/{user}/{body.request_id}")) if body.request_id else uid()
        if body.request_id and c.one("SELECT id FROM meal_logs WHERE user_id=? AND id=?", (user, mid)):
            return meal_view(c, mid, user, lang)
        c.run(
            """INSERT INTO meal_logs(id,user_id,logged_date,meal_type,input_method,status)
               VALUES(?,?,?,?,'manual','confirmed')""",
            (mid, user, checked_day(body.logged_date), body.meal_type),
        )
        write_items(c, user, mid, body, None)
        return meal_view(c, mid, user, lang)


@api.post("/meals/quick", status_code=201)
def quick_meal(body: QuickMeal, lang: str = lang_dep, user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        mid = str(uuid5(NAMESPACE_URL, f"rasa/quick/{user}/{body.request_id}")) if body.request_id else uid()
        if body.request_id and c.one("SELECT id FROM meal_logs WHERE user_id=? AND id=?", (user, mid)):
            return meal_view(c, mid, user, lang)
        cal = round(float(body.calories), 2)
        c.run(
            """INSERT INTO meal_logs(id,user_id,logged_date,meal_type,input_method,status,total_calories)
               VALUES(?,?,?,?,'quick','confirmed',?)""",
            (mid, user, checked_day(body.logged_date), body.meal_type, cal),
        )
        c.run(
            """INSERT INTO meal_log_items(id,meal_log_id,food_id,item_name,cooking_method,weight_g,
               calories,carbs_g,protein_g,fat_g,data_source_label,fiber_g)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                uid(),
                mid,
                None,
                body.item_name.strip(),
                "",
                100.0,
                cal,
                round(float(body.carbs_g), 2),
                round(float(body.protein_g), 2),
                round(float(body.fat_g), 2),
                "quick_add",
                None if body.fiber_g is None else round(float(body.fiber_g), 2),
            ),
        )
        return meal_view(c, mid, user, lang)


@api.get("/foods/presets")
def get_food_presets(lang: str = lang_dep, user=user_dep):
    return {"version": f"v3.7-{lang}", "items": presets.list_presets(lang)}


@api.post("/meals/preset", status_code=201)
def log_preset_meal(body: PresetMealCreate, lang: str = lang_dep, user=user_dep):
    preset = presets.PRESET_BY_ID.get(body.preset_id)
    if not preset:
        raise HTTPException(404, "Preset makanan tidak ditemukan.")
    mult = float(body.multiplier)
    is_en = lang == "en"
    with db(True) as c:
        c.lock_user(user)
        mid = str(uuid5(NAMESPACE_URL, f"rasa/preset/{user}/{body.request_id}")) if body.request_id else uid()
        if body.request_id and c.one("SELECT id FROM meal_logs WHERE user_id=? AND id=?", (user, mid)):
            return meal_view(c, mid, user, lang)
        total = round(sum(comp["calories"] * mult for comp in preset["components"]), 2)
        c.run(
            """INSERT INTO meal_logs(id,user_id,logged_date,meal_type,input_method,status,total_calories)
               VALUES(?,?,?,?,'preset','confirmed',?)""",
            (mid, user, checked_day(body.logged_date), body.meal_type, total),
        )
        for comp in preset["components"]:
            c.run(
                """INSERT INTO meal_log_items(id,meal_log_id,food_id,item_name,cooking_method,weight_g,
                   calories,carbs_g,protein_g,fat_g,data_source_label,fiber_g)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    uid(),
                    mid,
                    None,
                    comp["name_en"] if is_en else comp["name_id"],
                    "",
                    round(comp["weight_g"] * mult, 1),
                    round(comp["calories"] * mult, 2),
                    round(comp["carbs_g"] * mult, 2),
                    round(comp["protein_g"] * mult, 2),
                    round(comp["fat_g"] * mult, 2),
                    "preset_id",
                    round(comp["fiber_g"] * mult, 2),
                ),
            )
        return meal_view(c, mid, user, lang)


@api.post("/meals/copy-yesterday", status_code=201)
def copy_yesterday_meal(body: CopyYesterdayMeal, lang: str = lang_dep, user=user_dep):
    target_str = checked_day(body.target_date)
    prev_str = str(body.target_date - timedelta(days=1))
    with db(True) as c:
        c.lock_user(user)
        prev_meals = c.all(
            """SELECT id FROM meal_logs
               WHERE user_id=? AND logged_date=? AND meal_type=? AND status='confirmed'
               ORDER BY created_at, id""",
            (user, prev_str, body.meal_type),
        )
        if not prev_meals:
            raise HTTPException(404, "Tidak ada catatan kemarin untuk waktu makan ini.")
        created = []
        for pm in prev_meals:
            items = c.all("SELECT * FROM meal_log_items WHERE meal_log_id=? ORDER BY id", (pm["id"],))
            if not items:
                continue
            new_mid = uid()
            total = round(sum(float(i["calories"]) for i in items), 2)
            c.run(
                """INSERT INTO meal_logs(id,user_id,logged_date,meal_type,input_method,status,total_calories)
                   VALUES(?,?,?,?,'duplicate','confirmed',?)""",
                (new_mid, user, target_str, body.meal_type, total),
            )
            micro_cols = ",".join(MICRO_FIELDS)
            micro_qs = ",".join("?" for _ in MICRO_FIELDS)
            for i in items:
                c.run(
                    f"""INSERT INTO meal_log_items(id,meal_log_id,food_id,item_name,cooking_method,weight_g,
                       calories,carbs_g,protein_g,fat_g,data_source_label,fiber_g,{micro_cols})
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,{micro_qs})""",
                    (
                        uid(), new_mid, i["food_id"], i["item_name"], i["cooking_method"],
                        i["weight_g"], i["calories"], i["carbs_g"], i["protein_g"],
                        i["fat_g"], i["data_source_label"], i["fiber_g"],
                        *(i.get(k) for k in MICRO_FIELDS),
                    ),
                )
            created.append(meal_view(c, new_mid, user, lang))
        return {"copied": len(created), "meals": created}


@api.post("/meals/{mid}/duplicate", status_code=201)
def duplicate_meal(mid: str, body: DuplicateMeal, lang: str = lang_dep, user=user_dep):
    target_day = checked_day(body.logged_date or today())
    with db(True) as c:
        c.lock_user(user)
        orig = meal_header(c, mid, user)
        if orig["status"] != "confirmed":
            raise HTTPException(422, "Hanya catatan makan terkonfirmasi yang dapat disalin.")
        items = c.all("SELECT * FROM meal_log_items WHERE meal_log_id=? ORDER BY id", (mid,))
        if not items:
            raise HTTPException(422, "Catatan makan tidak memiliki item.")
        new_mid = uid()
        mtype = body.meal_type or orig["meal_type"]
        total = round(sum(float(i["calories"]) for i in items), 2)
        c.run(
            """INSERT INTO meal_logs(id,user_id,logged_date,meal_type,input_method,status,total_calories)
               VALUES(?,?,?,?,'duplicate','confirmed',?)""",
            (new_mid, user, target_day, mtype, total),
        )
        micro_cols = ",".join(MICRO_FIELDS)
        micro_qs = ",".join("?" for _ in MICRO_FIELDS)
        for i in items:
            c.run(
                f"""INSERT INTO meal_log_items(id,meal_log_id,food_id,item_name,cooking_method,weight_g,
                   calories,carbs_g,protein_g,fat_g,data_source_label,fiber_g,{micro_cols})
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,{micro_qs})""",
                (
                    uid(),
                    new_mid,
                    i["food_id"],
                    i["item_name"],
                    i["cooking_method"],
                    i["weight_g"],
                    i["calories"],
                    i["carbs_g"],
                    i["protein_g"],
                    i["fat_g"],
                    i["data_source_label"],
                    i["fiber_g"],
                    *(i.get(k) for k in MICRO_FIELDS),
                ),
            )
        return meal_view(c, new_mid, user, lang)


@api.get("/templates")
def list_templates(lang: str = lang_dep, user=user_dep):
    with db() as c:
        rows = c.all("SELECT * FROM meal_templates WHERE user_id=? ORDER BY created_at DESC", (user,))
    for r in rows:
        r["items"] = [food_i18n.localize_item_name(i, lang) for i in json.loads(r.pop("items_json"))]
    return rows


@api.post("/templates", status_code=201)
def create_template(body: MealTemplateCreate, user=user_dep):
    tid = uid()
    resolved = []
    with db(True) as c:
        for item in body.items:
            food = c.one(
                "SELECT id,name,calories,carbs_g,protein_g,fat_g,fiber_g,source FROM foods WHERE id=? AND (created_by_user_id IS NULL OR created_by_user_id=?)",
                (item.food_id, user),
            )
            if not food:
                raise HTTPException(422, "Salah satu makanan di template tidak ditemukan.")
            resolved.append(
                {
                    "food_id": food["id"],
                    "item_name": food["name"],
                    "weight_g": item.weight_g,
                    "cooking_method": item.cooking_method,
                    "calories": round(food["calories"] * item.weight_g / 100, 1),
                }
            )
        c.run(
            "INSERT INTO meal_templates(id,user_id,name,meal_type,items_json) VALUES(?,?,?,?,?)",
            (tid, user, body.name, body.meal_type, json.dumps(resolved)),
        )
    return {"id": tid, "name": body.name, "meal_type": body.meal_type, "items": resolved}


@api.delete("/templates/{tid}")
def delete_template(tid: str, user=user_dep):
    with db(True) as c:
        res = c.run("DELETE FROM meal_templates WHERE id=? AND user_id=?", (tid, user))
        if not res.rowcount:
            raise HTTPException(404, "Template tidak ditemukan.")
    return {"ok": True}


@api.post("/templates/{tid}/log", status_code=201)
def log_template(tid: str, body: DuplicateMeal, user=user_dep):
    day_val = body.logged_date or today()
    with db(True) as c:
        c.lock_user(user)
        tpl = c.one("SELECT * FROM meal_templates WHERE id=? AND user_id=?", (tid, user))
        if not tpl:
            raise HTTPException(404, "Template tidak ditemukan.")
        raw_items = json.loads(tpl["items_json"])
        meal_body = Meal(
            meal_type=body.meal_type or tpl["meal_type"],
            logged_date=day_val,
            items=[
                {"food_id": i["food_id"], "weight_g": i["weight_g"], "cooking_method": i.get("cooking_method", "")}
                for i in raw_items
            ],
        )
        mid = uid()
        c.run(
            """INSERT INTO meal_logs(id,user_id,logged_date,meal_type,input_method,status)
               VALUES(?,?,?,?,'template','confirmed')""",
            (mid, user, checked_day(day_val), meal_body.meal_type),
        )
        write_items(c, user, mid, meal_body, None)
        return meal_view(c, mid, user)


@api.get("/water")
def get_water(day: date | None = Query(None, alias="date"), user=user_dep):
    d = str(day or today())
    with db() as c:
        bio = c.one(
            """SELECT b.weight_kg FROM user_biometrics b JOIN daily_targets t
               ON t.biometric_id=b.id WHERE t.user_id=? AND t.is_active=1""",
            (user,),
        )
        entries = c.all(
            "SELECT id, amount_ml, created_at FROM water_logs WHERE user_id=? AND logged_date=? ORDER BY created_at DESC",
            (user, d),
        )
    target_ml = int(max(1500, min(3500, round(float(bio["weight_kg"]) * 35 / 50) * 50))) if bio else 2000
    consumed_ml = sum(int(e["amount_ml"]) for e in entries)
    return {
        "date": d,
        "target_ml": target_ml,
        "consumed_ml": consumed_ml,
        "percent": min(100, int(round(100 * consumed_ml / target_ml))) if target_ml else 0,
        "entries": entries,
    }


@api.post("/water", status_code=201)
def add_water(body: WaterEntry, user=user_dep):
    d = checked_day(body.logged_date or today())
    wid = uid()
    with db(True) as c:
        c.run(
            "INSERT INTO water_logs(id,user_id,logged_date,amount_ml) VALUES(?,?,?,?)",
            (wid, user, d, body.amount_ml),
        )
    return get_water(date.fromisoformat(d), user)


@api.delete("/water/{wid}")
def delete_water(wid: str, user=user_dep):
    with db(True) as c:
        res = c.run("DELETE FROM water_logs WHERE id=? AND user_id=?", (wid, user))
        if not res.rowcount:
            raise HTTPException(404, "Catatan air minum tidak ditemukan.")
    return {"ok": True}


@api.put("/meals/{mid}/confirm")
def confirm(mid: str, body: Meal, lang: str = lang_dep, user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        row = meal_header(c, mid, user)
        if row["status"] == "confirmed":
            return meal_view(c, mid, user, lang)
        choices = refresh_choices(c, json.loads(row["ai_raw_response"] or "[]"))
        write_items(c, user, mid, body, choices)
        # Self-improving AI scan loop: record when user corrects food identity or weight >= 15%
        try:
            for item in body.items:
                if item.candidate is not None and 0 <= item.candidate < len(choices):
                    cand = choices[item.candidate]
                    ai_name = str(cand.get("item_name") or "").strip()
                    ai_method = str(cand.get("cooking_method") or "").strip()
                    ai_w = float(cand.get("weight_g") or 0.0)
                    chosen_food = c.one("SELECT name FROM foods WHERE id=?", (item.food_id,)) if item.food_id else None
                    corr_name = (chosen_food["name"] if chosen_food else ai_name).strip()
                    name_changed = bool(ai_name and corr_name and ai_name.lower() != corr_name.lower())
                    weight_changed = bool(ai_w > 0 and abs(item.weight_g - ai_w) / ai_w >= 0.15)
                    if name_changed or weight_changed:
                        c.run(
                            """INSERT INTO scan_feedback(id,user_id,ai_item_name,ai_cooking_method,corrected_name,ai_weight_g,corrected_weight_g)
                               VALUES(?,?,?,?,?,?,?)""",
                            (uid(), user, ai_name[:100], ai_method[:60], corr_name[:100], ai_w, float(item.weight_g)),
                        )
        except Exception:
            pass
        return meal_view(c, mid, user, lang)


@api.get("/meals/{mid}")
def detail(mid: str, lang: str = lang_dep, user=user_dep):
    with db() as c:
        return meal_view(c, mid, user, lang)


@api.get("/meals/{mid}/photo")
def meal_photo(mid: str, user=user_dep):
    with db() as c:
        key = meal_header(c, mid, user)["photo_key"]
    if not key:
        raise HTTPException(404, "Foto tidak tersedia.")
    data = vision.read_photo(key)
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=300"})


@api.delete("/meals/{mid}")
def delete(mid: str, user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        row = meal_header(c, mid, user)
        c.run("DELETE FROM meal_logs WHERE id=?", (mid,))
    if row["photo_key"]:
        vision.remove_photo(row["photo_key"])
    return {"ok": True}


def _candidate_from_food(item, food):
    density = {k: food[k] for k in (*NUTRIENTS, "fiber_g")}
    source_label = food["source"]
    if source_label == "ai_estimate":
        source_label = "community_catalog"
    return dict(
        reference_query=item.search_en or item.item_name,
        item_name=food["name"],
        food_id=food["id"],
        cooking_method=item.cooking_method,
        weight_g=item.weight_g,
        optional=item.optional,
        x=item.x,
        y=item.y,
        data_source_label=source_label,
        per_100g=density,
        **{k: round(food[k] * item.weight_g / 100, 2) for k in NUTRIENTS},
    )


def _is_raw_label(text: str) -> bool:
    low = f" {(text or '').lower()} "
    return any(tok in low for tok in (" mentah", "mentah ", " raw", "raw ", ", raw", "uncooked"))


def _match_local_or_usda(c, item):
    name = item.item_name.lower().strip()
    method_low = (item.cooking_method or "").lower().strip()
    wants_raw = _is_raw_label(name) or _is_raw_label(method_low) or _is_raw_label(item.search_en)

    def _safe(candidate):
        if not candidate:
            return None
        if not wants_raw and _is_raw_label(candidate.get("name") or ""):
            return None
        return candidate

    aliases = {
        "nasi": "nasi putih",
        "nasi kukus": "nasi putih",
        "telur ayam rebus": "telur rebus",
        "tahu kuning": "tahu bumbu kuning",
        "tahu bumbu": "tahu bumbu kuning",
        "tahu opor": "tahu bumbu kuning",
        "tahu santan": "tahu bumbu kuning",
        "telur puyuh": "telur puyuh rebus",
        "sawi hijau tumis": "tumis sawi hijau",
        "sawi tumis": "tumis sawi hijau",
        "pakcoy tumis": "tumis pakcoy",
        "kangkung tumis": "tumis kangkung",
    }
    proposed = aliases.get(name, name)
    food = None
    for value in (proposed + " " + item.cooking_method.lower(), proposed):
        food = _safe(c.one("""SELECT * FROM foods WHERE lower(name)=? AND created_by_user_id IS NULL""", (value.strip(),)))
        if food:
            return food
    id_aliases = {
        "oatmeal": "173905", "bubur oatmeal": "173905", "bubur oat": "173905", "oats matang": "173905",
        "oats kering": "169705", "dry oats": "169705", "oat utuh kering": "169705",
        "telur": "171287", "egg": "171287", "telur kocok": "171287", "scrambled egg": "171287",
        "scrambled eggs": "171287", "fried egg": "171287", "telur ceplok": "171287",
        "stroberi": "167762", "strawberries": "167762", "strawberry": "167762",
        "raspberry": "167755", "raspberries": "167755", "blueberry": "171711", "blueberries": "171711",
        "blackberry": "173946", "blackberries": "173946", "shrimp crackers": "BP045",
        "kerupuk udang": "BP045", "greek yogurt nonfat": "170894", "nonfat greek yogurt": "170894",
    }
    fid = id_aliases.get(name)
    if name in {"oatmeal", "oats", "oat"} and item.cooking_method.lower() in {"dry", "raw", "kering", "mentah"}:
        fid = "169705"
    if fid:
        food = c.one("SELECT * FROM foods WHERE id=? AND created_by_user_id IS NULL", (fid,))
        if food:
            return food
    food = _safe(local_names.resolve(c, name, item.cooking_method))
    if food:
        return food
    est = item.per_100g
    est_nut = dict(calories=est.calories, carbs_g=est.carbs_g, protein_g=est.protein_g, fat_g=est.fat_g, fiber_g=est.fiber_g)
    food = _safe(catalog.find_existing_food(c, item.item_name, item.search_en, est_nut))
    if food:
        return food
    method = item.cooking_method.strip().lower()
    preparation = {
        "matang": "cooked", "mentah": "raw", "segar": "raw", "rebus": "boiled",
        "kukus": "steamed", "panggang": "roasted", "goreng": "fried",
    }.get(method, method)
    terms = []
    if item.search_en:
        if preparation and preparation not in reference.normalize(item.search_en).split():
            terms.append(item.search_en + " " + preparation)
        terms.append(item.search_en)
    if method:
        terms.append(item.item_name + " " + method)
    terms.append(item.item_name)
    for term in terms:
        ref_id = reference.exact_id(term)
        if ref_id:
            cand = reference.index()[0].get(ref_id)
            if _safe(cand):
                return reference.add(c, ref_id) or cand
    for term in terms:
        ref_row = _safe(reference.best_match(term))
        if ref_row:
            return reference.add(c, ref_row["id"]) or ref_row
    return None


def _finalize_global_food(c, item, off_match):
    est = item.per_100g
    if off_match:
        nut = dict(
            calories=off_match["calories"],
            carbs_g=off_match["carbs_g"],
            protein_g=off_match["protein_g"],
            fat_g=off_match["fat_g"],
            fiber_g=off_match["fiber_g"],
        )
        existing = catalog.find_existing_food(c, off_match["name"], item.item_name, nut)
        if existing:
            return existing
        norm_key = catalog.canonical_key(item.item_name) or catalog.normalize_food_name(item.item_name) or item.item_name.lower().strip()
        fid = str(uuid5(NAMESPACE_URL, json.dumps(["global-off", norm_key])))
        micro_cols = ",".join(MICRO_FIELDS)
        micro_qs = ",".join("?" for _ in MICRO_FIELDS)
        c.run(
            f"""INSERT INTO foods(id,name,source,source_ref,created_by_user_id,calories,carbs_g,protein_g,fat_g,fiber_g,{micro_cols})
               VALUES(?,?,?,?,?,?,?,?,?,?,{micro_qs}) ON CONFLICT(id) DO NOTHING""",
            (
                fid,
                item.item_name.strip(),
                "openfoodfacts",
                off_match.get("source_ref") or "OFF Global",
                None,
                nut["calories"], nut["carbs_g"], nut["protein_g"], nut["fat_g"], nut["fiber_g"],
                *(off_match.get(k) for k in MICRO_FIELDS),
            ),
        )
        return c.one("SELECT * FROM foods WHERE id=?", (fid,))
    nut = dict(calories=est.calories, carbs_g=est.carbs_g, protein_g=est.protein_g, fat_g=est.fat_g, fiber_g=est.fiber_g)
    existing = catalog.find_existing_food(c, item.item_name, item.search_en, nut)
    if existing:
        return existing
    norm_key = catalog.canonical_key(item.item_name) or catalog.normalize_food_name(item.item_name) or item.item_name.lower().strip()
    fid = str(uuid5(NAMESPACE_URL, json.dumps(["global-scan", norm_key])))
    micro_cols = ",".join(MICRO_FIELDS)
    micro_qs = ",".join("?" for _ in MICRO_FIELDS)
    c.run(
        f"""INSERT INTO foods(id,name,source,source_ref,created_by_user_id,calories,carbs_g,protein_g,fat_g,fiber_g,{micro_cols})
           VALUES(?,?,?,?,?,?,?,?,?,?,{micro_qs}) ON CONFLICT(id) DO NOTHING""",
        (
            fid,
            item.item_name.strip(),
            "community_catalog",
            item.cooking_method.strip().lower() or "Katalog scan",
            None,
            est.calories, est.carbs_g, est.protein_g, est.fat_g, est.fiber_g,
            *(getattr(est, k, None) for k in MICRO_FIELDS),
        ),
    )
    return c.one("SELECT * FROM foods WHERE id=?", (fid,))


@api.post("/meals/scan")
async def scan(
    file: UploadFile = File(...),
    meal_type: MealType = Form(...),
    logged_date: date = Form(...),
    share_with_groq: bool = Form(False),
    share_with_ai: bool = Form(False),
    food_hint: str = Form(""),
    lang: str = lang_dep,
    user=user_dep,
):
    active_prov = vision.provider()
    if active_prov == "disabled":
        raise HTTPException(503, "Pemindaian foto belum diaktifkan pada hosting ini.")
    if active_prov in ("groq", "gemini") and not (share_with_groq or share_with_ai):
        prov_label = "Gemini" if active_prov == "gemini" else "Groq"
        raise HTTPException(422, f"Setujui pengiriman foto ke {prov_label} untuk pemindaian ini.")
    day = checked_day(logged_date)
    raw = await file.read(10_000_001)
    if len(raw) > 10_000_000:
        raise HTTPException(413, "Ukuran foto maksimal 10 MB.")
    image = vision.clean_image(raw)
    usage_day = str(today())
    scan_limit = int(os.getenv("SCAN_LIMIT", "10"))
    if scan_limit > 0:
        with db(True) as c:
            result = c.run(
                """INSERT INTO scan_usage VALUES(?,?,1) ON CONFLICT(user_id,day) DO UPDATE
                   SET attempts=scan_usage.attempts+1 WHERE scan_usage.attempts<?""",
                (user, usage_day, scan_limit),
            )
            if not result.rowcount:
                raise HTTPException(429, "Kuota pemindaian harian sudah tercapai.")
    key = None
    try:
        learned_hints = []
        try:
            with db() as c:
                fb_rows = c.all(
                    """SELECT ai_item_name, corrected_name, ai_weight_g, corrected_weight_g
                       FROM scan_feedback
                       WHERE user_id=? OR created_at >= CURRENT_TIMESTAMP
                       ORDER BY CASE WHEN user_id=? THEN 0 ELSE 1 END, created_at DESC LIMIT 8""",
                    (user, user),
                )
                for fb in fb_rows:
                    if fb["ai_item_name"].lower() != fb["corrected_name"].lower():
                        learned_hints.append(f"Jika terlihat mirip '{fb['ai_item_name']}', pengguna sebelumnya mengoreksi menjadi '{fb['corrected_name']}'.")
                    elif fb.get("corrected_weight_g"):
                        learned_hints.append(f"Porsi '{fb['corrected_name']}' pengguna biasanya sekitar {round(float(fb['corrected_weight_g']))} g.")
        except Exception:
            pass
        items = await vision.detect_async(image, food_hint=food_hint, language=lang, learned_hints=learned_hints)
        mid = uid()
        if not vision.HOSTED or os.getenv("S3_BUCKET"):
            key = f"{user}/{mid}.jpg"
            vision.save_photo(key, image)
        matched_foods = [None] * len(items)
        unmatched_indices = []
        with db(True) as c:
            if c.one("SELECT 1 FROM foods WHERE source='ai_estimate' LIMIT 1"):
                catalog.deduplicate_foods(c)
            for idx, item in enumerate(items):
                food = _match_local_or_usda(c, item)
                if food:
                    matched_foods[idx] = food
                else:
                    unmatched_indices.append(idx)
        off_results = {}
        if unmatched_indices:
            queries = [items[i].search_en or items[i].item_name for i in unmatched_indices]
            fetched = await asyncio.gather(*(barcodes.search_official_off(q) for q in queries), return_exceptions=True)
            for idx, res in zip(unmatched_indices, fetched):
                off_results[idx] = res if isinstance(res, dict) else None
        with db(True) as c:
            for idx in unmatched_indices:
                matched_foods[idx] = _finalize_global_food(c, items[idx], off_results.get(idx))
            candidates = [_candidate_from_food(items[i], matched_foods[i]) for i in range(len(items))]
            c.run(
                """INSERT INTO meal_logs(id,user_id,logged_date,meal_type,input_method,status,photo_key,
                   ai_raw_response,model) VALUES(?,?,?,?,'ai_photo','draft',?,?,?)""",
                (mid, user, day, meal_type, key, json.dumps(candidates), vision.model_name()),
            )
            return meal_view(c, mid, user, lang)
    except Exception:
        if scan_limit > 0:
            with db(True) as c:
                c.run("UPDATE scan_usage SET attempts=attempts-1 WHERE user_id=? AND day=?", (user, usage_day))
        if key:
            vision.remove_photo(key)
        raise


def reminder_settings(c, user):
    row = c.one("SELECT enabled,at_time,dismissed_day FROM intake_reminders WHERE user_id=?", (user,))
    return row or dict(enabled=1, at_time="20:00", dismissed_day=None)


@api.get("/reminders")
def reminder(user=user_dep):
    now = datetime.now(WIB)
    day = str(now.date())
    with db() as c:
        pref = reminder_settings(c, user)
        enabled = bool(pref["enabled"])
        scheduled = datetime.fromisoformat(day + "T" + pref["at_time"]).replace(tzinfo=WIB)
        gaps = {}
        if enabled and str(pref["dismissed_day"]) != day:
            target = c.one(
                """SELECT target_calories AS calories,carbs_g,protein_g,fat_g FROM daily_targets
                   WHERE user_id=? AND effective_date<=? ORDER BY revision DESC LIMIT 1""",
                (user, day),
            )
            if target:
                sums = c.one(
                    "SELECT " + ",".join(f"COALESCE(SUM(i.{k}),0) AS {k}" for k in NUTRIENTS)
                    + """ FROM meal_log_items i JOIN meal_logs m ON m.id=i.meal_log_id
                          WHERE m.user_id=? AND m.logged_date=? AND m.status='confirmed'""",
                    (user, day),
                )
                for k in NUTRIENTS:
                    diff = round(target[k] - sums[k], 1)
                    if diff > 0:
                        gaps[k] = diff
        return dict(
            enabled=enabled,
            at_time=pref["at_time"],
            date=day,
            owner=user,
            schedule_at=scheduled.isoformat() if gaps and now < scheduled else None,
            gaps=gaps if now >= scheduled else {},
        )


@api.put("/reminders")
def change_reminder(body: ReminderSettings, user=user_dep):
    with db(True) as c:
        c.run(
            """INSERT INTO intake_reminders(user_id,enabled,at_time) VALUES(?,?,?)
               ON CONFLICT(user_id) DO UPDATE SET enabled=excluded.enabled,at_time=excluded.at_time""",
            (user, int(body.enabled), body.at_time),
        )
    return {"ok": True}


@api.post("/reminders/dismiss")
def dismiss_reminder(user=user_dep):
    with db(True) as c:
        c.run(
            """INSERT INTO intake_reminders(user_id,dismissed_day) VALUES(?,?)
               ON CONFLICT(user_id) DO UPDATE SET dismissed_day=excluded.dismissed_day""",
            (user, str(today())),
        )
    return {"ok": True}


@api.get("/dashboard/daily")
def daily(day: date | None = Query(None, alias="date"), lang: str = lang_dep, user=user_dep):
    day = day or today()
    with db() as c:
        target = target_view(
            c.one(
                """SELECT * FROM daily_targets WHERE user_id=? AND effective_date<=?
                   ORDER BY revision DESC LIMIT 1""",
                (user, str(day)),
            )
        )
        rows = c.all(
            """SELECT id FROM meal_logs WHERE user_id=? AND logged_date=?
               ORDER BY created_at,id""",
            (user, str(day)),
        )
        all_meals = [meal_view(c, r["id"], user, lang) for r in rows]
        meals = [r for r in all_meals if r["status"] == "confirmed"]
        totals = {k: round(sum(i[k] for m in meals for i in m["items"]), 2) for k in NUTRIENTS}
        totals.update(sum_daily_micronutrients(meals))
        goals = {"calories": target["energy"]["target_calories"], **target["macronutrients"]} if target else {}
        week = c.all(
            """SELECT logged_date,SUM(total_calories) AS calories FROM meal_logs
               WHERE user_id=? AND status='confirmed' AND logged_date BETWEEN ? AND ?
               GROUP BY logged_date ORDER BY logged_date""",
            (user, str(day - timedelta(days=6)), str(day)),
        )
        return dict(
            date=day,
            target=target,
            consumed=totals,
            remaining={k: round(v - totals[k], 2) for k, v in goals.items()},
            meals=meals,
            drafts=[r for r in all_meals if r["status"] == "draft"],
            week=week,
        )


@api.get("/dashboard/weekly")
def weekly_summary(day: date | None = Query(None, alias="date"), user=user_dep):
    end = day or today()
    start = end - timedelta(days=6)
    with db() as c:
        rows = c.all(
            """SELECT m.logged_date,
                      COALESCE(SUM(i.calories),0) AS calories,
                      COALESCE(SUM(i.carbs_g),0) AS carbs_g,
                      COALESCE(SUM(i.protein_g),0) AS protein_g,
                      COALESCE(SUM(i.fat_g),0) AS fat_g,
                      COALESCE(SUM(COALESCE(i.fiber_g,0)),0) AS fiber_g
               FROM meal_logs m JOIN meal_log_items i ON i.meal_log_id=m.id
               WHERE m.user_id=? AND m.status='confirmed' AND m.logged_date BETWEEN ? AND ?
               GROUP BY m.logged_date ORDER BY m.logged_date""",
            (user, str(start), str(end)),
        )
        water_rows = c.all(
            """SELECT logged_date, COALESCE(SUM(amount_ml),0) AS ml FROM water_logs
               WHERE user_id=? AND logged_date BETWEEN ? AND ? GROUP BY logged_date""",
            (user, str(start), str(end)),
        )
        logged_dates = {str(r["logged_date"]) for r in rows}
    streak = 0
    cursor = end
    while str(cursor) in logged_dates:
        streak += 1
        cursor -= timedelta(days=1)
    days_logged = len(rows)
    denom = max(1, days_logged)
    averages = {
        k: round(sum(float(r[k]) for r in rows) / denom, 1)
        for k in ("calories", "carbs_g", "protein_g", "fat_g", "fiber_g")
    }
    avg_water = round(sum(int(w["ml"]) for w in water_rows) / max(1, len(water_rows))) if water_rows else 0
    return {
        "start_date": str(start),
        "end_date": str(end),
        "days_logged": days_logged,
        "streak_days": streak,
        "averages": averages,
        "average_water_ml": avg_water,
        "days": rows,
    }


@api.get("/dashboard/bundle")
def dashboard_bundle(day: date | None = Query(None, alias="date"), lang: str = lang_dep, user=user_dep):
    target_day = day or today()
    d_str = str(target_day)
    start_str = str(target_day - timedelta(days=6))
    with db() as c:
        prof = dict(
            scan_provider=vision.provider(),
            user=c.one("SELECT email,birth_date,gender,display_name FROM users WHERE id=?", (user,)),
            biometrics=c.one(
                """SELECT b.* FROM user_biometrics b JOIN daily_targets t
                   ON t.biometric_id=b.id WHERE t.user_id=? AND t.is_active=1""",
                (user,),
            ),
        )
        target = target_view(
            c.one(
                """SELECT * FROM daily_targets WHERE user_id=? AND effective_date<=?
                   ORDER BY revision DESC LIMIT 1""",
                (user, d_str),
            )
        )
        meal_rows = c.all(
            """SELECT id FROM meal_logs WHERE user_id=? AND logged_date=?
               ORDER BY created_at,id""",
            (user, d_str),
        )
        all_meals = [meal_view(c, r["id"], user, lang) for r in meal_rows]
        confirmed = [r for r in all_meals if r["status"] == "confirmed"]
        totals = {k: round(sum(i[k] for m in confirmed for i in m["items"]), 2) for k in NUTRIENTS}
        totals.update(sum_daily_micronutrients(confirmed))
        goals = {"calories": target["energy"]["target_calories"], **target["macronutrients"]} if target else {}
        week = c.all(
            """SELECT logged_date,SUM(total_calories) AS calories FROM meal_logs
               WHERE user_id=? AND status='confirmed' AND logged_date BETWEEN ? AND ?
               GROUP BY logged_date ORDER BY logged_date""",
            (user, start_str, d_str),
        )
        daily_payload = dict(
            date=target_day,
            target=target,
            consumed=totals,
            remaining={k: round(v - totals[k], 2) for k, v in goals.items()},
            meals=confirmed,
            drafts=[r for r in all_meals if r["status"] == "draft"],
            week=week,
        )
        # Water
        bio = prof["biometrics"]
        water_entries = c.all(
            "SELECT id, amount_ml, created_at FROM water_logs WHERE user_id=? AND logged_date=? ORDER BY created_at DESC",
            (user, d_str),
        )
        target_ml = int(max(1500, min(3500, round(float(bio["weight_kg"]) * 35 / 50) * 50))) if bio else 2000
        consumed_ml = sum(int(e["amount_ml"]) for e in water_entries)
        activity_payload = get_day_activity_summary(c, user, d_str)
        water_payload = {
            "date": d_str,
            "target_ml": target_ml,
            "consumed_ml": consumed_ml,
            "percent": min(100, int(round(100 * consumed_ml / target_ml))) if target_ml else 0,
            "entries": water_entries,
        }
        # Weekly summary
        wk_rows = c.all(
            """SELECT m.logged_date,
                      COALESCE(SUM(i.calories),0) AS calories,
                      COALESCE(SUM(i.carbs_g),0) AS carbs_g,
                      COALESCE(SUM(i.protein_g),0) AS protein_g,
                      COALESCE(SUM(i.fat_g),0) AS fat_g,
                      COALESCE(SUM(COALESCE(i.fiber_g,0)),0) AS fiber_g
               FROM meal_logs m JOIN meal_log_items i ON i.meal_log_id=m.id
               WHERE m.user_id=? AND m.status='confirmed' AND m.logged_date BETWEEN ? AND ?
               GROUP BY m.logged_date ORDER BY m.logged_date""",
            (user, start_str, d_str),
        )
        wk_water = c.all(
            """SELECT logged_date, COALESCE(SUM(amount_ml),0) AS ml FROM water_logs
               WHERE user_id=? AND logged_date BETWEEN ? AND ? GROUP BY logged_date""",
            (user, start_str, d_str),
        )
        logged_dates = {str(r["logged_date"]) for r in wk_rows}
        streak = 0
        cursor = target_day
        while str(cursor) in logged_dates:
            streak += 1
            cursor -= timedelta(days=1)
        days_logged = len(wk_rows)
        denom = max(1, days_logged)
        weekly_payload = {
            "start_date": start_str,
            "end_date": d_str,
            "days_logged": days_logged,
            "streak_days": streak,
            "averages": {
                k: round(sum(float(r[k]) for r in wk_rows) / denom, 1)
                for k in ("calories", "carbs_g", "protein_g", "fat_g", "fiber_g")
            },
            "average_water_ml": round(sum(int(w["ml"]) for w in wk_water) / max(1, len(wk_water))) if wk_water else 0,
            "days": wk_rows,
        }
        # Weight history
        wt_rows = c.all(
            """SELECT id, weight_kg, target_weight_kg, recorded_at FROM user_biometrics
               WHERE user_id=? ORDER BY recorded_at ASC, id ASC""",
            (user,),
        )
        if not wt_rows:
            weight_payload = {"entries": [], "current_weight_kg": None, "start_weight_kg": None, "target_weight_kg": None, "delta_to_target_kg": None}
        else:
            current_w = float(wt_rows[-1]["weight_kg"])
            start_w = float(wt_rows[0]["weight_kg"])
            tgt_w = wt_rows[-1]["target_weight_kg"]
            if tgt_w is None:
                for r in reversed(wt_rows):
                    if r["target_weight_kg"] is not None:
                        tgt_w = r["target_weight_kg"]
                        break
            tgt_val = None if tgt_w is None else float(tgt_w)
            weight_payload = {
                "entries": [{"date": str(r["recorded_at"])[:10], "weight_kg": round(float(r["weight_kg"]), 1)} for r in wt_rows[-20:]],
                "current_weight_kg": round(current_w, 1),
                "start_weight_kg": round(start_w, 1),
                "target_weight_kg": None if tgt_val is None else round(tgt_val, 1),
                "delta_to_target_kg": None if tgt_val is None else round(current_w - tgt_val, 1),
            }
        recent_payload = _recent_foods_data(c, user, lang, limit=12)
        # Yesterday meals summary per meal_type for 1-tap Copy Yesterday
        prev_str = str(target_day - timedelta(days=1))
        y_rows = c.all(
            """SELECT id FROM meal_logs
               WHERE user_id=? AND logged_date=? AND status='confirmed'
               ORDER BY created_at, id""",
            (user, prev_str),
        )
        yesterday_meals = {}
        for yr in y_rows:
            mv = meal_view(c, yr["id"], user, lang)
            mt = mv["meal_type"]
            slot = yesterday_meals.setdefault(mt, {"calories": 0.0, "preview": []})
            slot["calories"] = round(slot["calories"] + float(mv["total_calories"] or 0), 1)
            for it in mv["items"]:
                if len(slot["preview"]) < 3:
                    slot["preview"].append(it["item_name"])

    # Gamification: 7-day strip, milestone, and 3 daily micro-goals
    milestones = [3, 7, 14, 30, 60, 100]
    current_milestone = max([m for m in milestones if streak >= m], default=0)
    next_milestone = next((m for m in milestones if m > streak), 100)
    days_strip = []
    for offset in range(6, -1, -1):
        dt = target_day - timedelta(days=offset)
        ds = str(dt)
        days_strip.append({"date": ds, "logged": ds in logged_dates, "is_today": offset == 0})
    distinct_meal_types = len({m["meal_type"] for m in confirmed})
    target_protein = float(target["macronutrients"]["protein_g"]) if target else 0.0
    protein_ok = bool(target_protein > 0 and totals["protein_g"] >= 0.8 * target_protein)
    water_ok = bool(water_payload["percent"] >= 100)
    meals_ok = distinct_meal_types >= 2
    micro_goals = [
        {"key": "meals", "done": meals_ok, "label_id": "Catat ≥2 waktu makan", "label_en": "Log ≥2 meal slots"},
        {"key": "protein", "done": protein_ok, "label_id": "Protein ≥80% target", "label_en": "Protein ≥80% of target"},
        {"key": "water", "done": water_ok, "label_id": "Target air minum 100%", "label_en": "100% water goal"},
    ]
    gamification = {
        "streak_days": streak,
        "current_milestone": current_milestone,
        "next_milestone": next_milestone,
        "days_strip": days_strip,
        "micro_goals": micro_goals,
        "completed_goals": sum(1 for g in micro_goals if g["done"]),
    }

    # Weekly Insights & Nutrition Score (0-100)
    goal_kcal = float(target["energy"]["target_calories"]) if target else 0.0
    avg_cal = float(weekly_payload["averages"]["calories"])
    avg_prot = float(weekly_payload["averages"]["protein_g"])
    avg_fiber = float(weekly_payload["averages"]["fiber_g"])
    consistency_pts = round(35 * min(1.0, days_logged / 7.0))
    if goal_kcal > 0 and days_logged > 0:
        cal_err = abs(avg_cal - goal_kcal) / goal_kcal
        cal_pts = round(35 * max(0.0, 1.0 - min(1.0, cal_err / 0.35)))
        avg_delta = round(avg_cal - goal_kcal)
    else:
        cal_pts = 0
        avg_delta = None
    if target_protein > 0 and days_logged > 0:
        prot_ratio = min(1.0, avg_prot / target_protein)
        prot_pts = round(30 * prot_ratio)
    else:
        prot_pts = 0
    nutrition_score = min(100, consistency_pts + cal_pts + prot_pts) if days_logged > 0 else 0
    best_day = None
    if wk_rows and goal_kcal > 0:
        best_row = min(wk_rows, key=lambda r: abs(float(r["calories"]) - goal_kcal))
        best_day = {"date": str(best_row["logged_date"]), "calories": round(float(best_row["calories"]))}
    elif wk_rows:
        best_row = max(wk_rows, key=lambda r: float(r["calories"]))
        best_day = {"date": str(best_row["logged_date"]), "calories": round(float(best_row["calories"]))}

    is_en = lang == "en"
    if days_logged == 0:
        tip = "Start logging your meals today to unlock your weekly nutrition score and personalized coaching tip." if is_en else "Mulai catat makan hari ini untuk membuka skor gizi mingguan dan saran otomatis."
    elif target_protein > 0 and avg_prot < 0.8 * target_protein:
        gap = max(1, round(target_protein - avg_prot))
        tip = f"Your average protein is {gap} g below target — try adding 2 boiled eggs, 100 g tempeh, or grilled chicken breast." if is_en else f"Rata-rata proteinmu masih kurang {gap} g/hari — coba tambah 2 butir telur, 100 g tempe, atau dada ayam."
    elif avg_delta is not None and avg_delta > goal_kcal * 0.15:
        tip = f"Average intake is +{avg_delta} kcal above target — trimming half a scoop of rice or sugary drinks helps rebalance." if is_en else f"Rata-rata asupan +{avg_delta} kkal di atas target — kurangi ½ centong nasi atau minuman manis untuk menyeimbangkan."
    elif avg_delta is not None and avg_delta < -goal_kcal * 0.2:
        tip = f"Average intake is {abs(avg_delta)} kcal below target — add a balanced snack so energy and recovery stay steady." if is_en else f"Rata-rata asupan {abs(avg_delta)} kkal di bawah target — tambahkan camilan bergizi agar energi tetap terjaga."
    elif avg_fiber < 18:
        tip = f"Average fiber is {avg_fiber:.1f} g/day — adding 1 serving of leafy greens, oats, or cut fruit will boost fullness." if is_en else f"Rata-rata serat baru {avg_fiber:.1f} g/hari — sisipkan 1 porsi sayur hijau, oatmeal, atau buah potong agar lebih kenyang."
    else:
        tip = "Great balance this week! Your calories and protein are tracking close to your daily target." if is_en else "Keseimbangan minggu ini sangat baik! Kalori dan proteinmu konsisten mendekati target harian."

    insights = {
        "nutrition_score": nutrition_score,
        "avg_calorie_delta": avg_delta,
        "best_day": best_day,
        "coach_tip": tip,
    }

    return {
        "profile": prof,
        "daily": daily_payload,
        "water": water_payload,
        "weekly": weekly_payload,
        "weight": weight_payload,
        "recent_foods": recent_payload,
        "yesterday_meals": yesterday_meals,
        "gamification": gamification,
        "insights": insights,
        "activity": activity_payload,
    }


@api.get("/reports/export")
def export_report(days: int = Query(7, ge=1, le=90), user=user_dep):
    end = today()
    start = end - timedelta(days=days - 1)
    with db() as c:
        rows = c.all(
            """SELECT m.logged_date, m.meal_type, i.item_name, i.cooking_method, i.weight_g,
                      i.calories, i.carbs_g, i.protein_g, i.fat_g, i.fiber_g, i.data_source_label
               FROM meal_logs m JOIN meal_log_items i ON i.meal_log_id=m.id
               WHERE m.user_id=? AND m.status='confirmed' AND m.logged_date BETWEEN ? AND ?
               ORDER BY m.logged_date DESC, m.created_at ASC""",
            (user, str(start), str(end)),
        )
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(
        ["Tanggal", "Waktu Makan", "Nama Makanan", "Cara Olah", "Berat (g)", "Kalori (kkal)", "Karbohidrat (g)", "Protein (g)", "Lemak (g)", "Serat (g)", "Sumber Data"]
    )
    for r in rows:
        writer.writerow(
            [
                r["logged_date"], r["meal_type"], r["item_name"], r["cooking_method"],
                r["weight_g"], r["calories"], r["carbs_g"], r["protein_g"], r["fat_g"],
                "" if r["fiber_g"] is None else r["fiber_g"], r["data_source_label"],
            ]
        )
    filename = f"macromate-laporan-{days}hari.csv"
    return Response(
        buf.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


app.include_router(api)
app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="website")
