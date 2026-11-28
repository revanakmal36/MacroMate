import json
import os
from contextlib import asynccontextmanager
from uuid import uuid5, NAMESPACE_URL
from datetime import date, datetime, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response
from . import auth, vision, reference, local_names, recipes
from .milestones import calorie_progress
from .db import db, init, uid, ROOT
from .models import Biometrics, ProfileEdit, Food, Meal, MealType, ReminderSettings
from .nutrition import calculate, today, NUTRIENTS, REFERENCES, WIB

@asynccontextmanager
async def lifespan(app):
    init()
    yield

app=FastAPI(title="VibeFuel • API jurnal gizi",version="1.0.0",lifespan=lifespan)
api=APIRouter(prefix="/api/v1")
api.include_router(auth.router)
from .chat import router as chat_router
api.include_router(chat_router)
user_dep=Depends(auth.current)


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


def checked_day(day):
    if day>today():
        raise HTTPException(422,"Tanggal pencatatan belum tiba.")
    return str(day)


def target_view(row):
    if not row:
        return None
    return dict(target_id=row["id"],age_calculated=row["age_calculated"],
        effective_date=row["effective_date"],age_guardrail_warning=None,
        energy={k:row[k] for k in ("bmr_kcal","tdee_kcal","target_calories","activity_multiplier")},
        macronutrients={k:row[k] for k in NUTRIENTS[1:]},
        scientific_metadata=dict(accuracy_label="Berbasis Jurnal Ilmiah",bmr_formula=row["bmr_formula_ref"],
             macro_standard=row["macro_standard_ref"],dois=json.loads(row["scientific_dois"])))


@api.get("/profile")
def profile(user=user_dep):
    with db() as c:
        return dict(scan_provider=vision.provider(), user=c.one("SELECT email,birth_date,gender,display_name FROM users WHERE id=?",(user,)),
                    biometrics=c.one("""SELECT b.* FROM user_biometrics b JOIN daily_targets t
                        ON t.biometric_id=b.id WHERE t.user_id=? AND t.is_active=1""",(user,)))


@api.post("/biometrics",status_code=201)
def biometrics(body:Biometrics,user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        return save_target(c,user,body)


@api.put("/profile")
def edit_profile(body:ProfileEdit,user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        c.run("UPDATE users SET display_name=?,birth_date=?,gender=? WHERE id=?",
              (body.display_name,str(body.birth_date),body.gender,user))
        bio=Biometrics(**body.model_dump(include=set(Biometrics.model_fields)))
        return save_target(c,user,bio)


def save_target(c,user,body):
    person=c.one("SELECT gender,birth_date FROM users WHERE id=?",(user,))
    day=today()
    out=calculate(person,body,day)
    bid,tid=uid(),uid()
    c.run("""INSERT INTO user_biometrics(id,user_id,weight_kg,height_cm,activity_level,goal_type,macro_mode)
             VALUES(?,?,?,?,?,?,?)""",(bid,user,*body.model_dump().values()))
    revision=c.one("SELECT COALESCE(MAX(revision),0)+1 AS n FROM daily_targets WHERE user_id=?",(user,))["n"]
    c.run("UPDATE daily_targets SET is_active=0 WHERE user_id=? AND is_active=1",(user,))
    record=dict(id=tid,user_id=user,biometric_id=bid,effective_date=str(day),revision=revision,is_active=1,
                **out)
    record["scientific_dois"]=json.dumps(out["scientific_dois"])
    c.run(f"INSERT INTO daily_targets({','.join(record)}) VALUES({','.join('?' for _ in record)})",
          tuple(record.values()))
    return target_view(record)


@api.get("/targets/active")
def active(user=user_dep):
    with db() as c:
        return target_view(c.one("SELECT * FROM daily_targets WHERE user_id=? AND is_active=1",(user,)))


@api.get("/references/scientific")
def references(user=user_dep):
    return [dict(author=a,topic=t,url="https://doi.org/"+d) for a,t,d in REFERENCES]


from pydantic import BaseModel, Field

class PersonalMenu(BaseModel):
    title: str = Field(min_length=1, max_length=100, pattern=r"\S")
    ingredients: str = Field(default="", max_length=2000)
    method: str = Field(default="", max_length=3000)

@api.get("/menu/personal")
def personal_menus(user=user_dep):
    with db() as c:
        return c.all("SELECT id,title,ingredients,method FROM personal_menus WHERE user_id=? ORDER BY title,id",(user,))

@api.post("/menu/personal",status_code=201)
def save_personal_menu(body:PersonalMenu,user=user_dep):
    menu = {k:v.strip() for k,v in body.model_dump().items()}
    with db(True) as c:
        mid = uid()
        c.run("INSERT INTO personal_menus(id,user_id,title,ingredients,method) VALUES(?,?,?,?,?)",
              (mid,user,menu["title"],menu["ingredients"],menu["method"]))
    return dict(id=mid,**menu)

@api.get("/menu/recommendations")
def menu(q:str=Query("", max_length=180), goal:Literal["lose","maintain","gain"]|None=None,
         meal:MealType="lunch", language:Literal["id","en"]="id", user=user_dep):
    with db() as c:
        profile=c.one("""SELECT b.*,u.birth_date,u.gender FROM daily_targets t
                         JOIN user_biometrics b ON b.id=t.biometric_id JOIN users u ON u.id=t.user_id
                         WHERE t.user_id=? AND t.is_active=1""",(user,))
        if not profile:
            raise HTTPException(409,"Lengkapi profil untuk mendapatkan rekomendasi menu.")
        goal,meal,include,exclude,unknown,query=recipes.parse_request(q,goal or profile["goal_type"],meal)
        bio=Biometrics(**{k:profile[k] for k in Biometrics.model_fields}).model_copy(update={"goal_type":goal})
        target=calculate(profile,bio,today())
        result=[] if unknown else recipes.recommend(c,target,meal,include,exclude,query,language)
        return dict(goal=goal,meal=meal,target_kcal=target["target_calories"],
                    share=recipes.SHARE[meal],recipes=result,unknown_terms=sorted(unknown))


@api.get("/foods/search")
def search(q:str=Query("",max_length=100),user=user_dep):
    with db() as c:
        return c.all("""SELECT * FROM foods WHERE (created_by_user_id IS NULL OR created_by_user_id=?)
                        AND NOT (source='tkpi_kemenkes' AND id IN ('DR007','DR018')) AND lower(name) LIKE ? ORDER BY name LIMIT 75""",(user,"%"+q.strip().lower()+"%"))


@api.get("/foods/reference")
def search_reference(q:str=Query(min_length=1,max_length=160),user=user_dep):
    return reference.search(q)


@api.post("/foods/reference/{fid}")
def import_reference(fid:str,user=user_dep):
    with db(True) as c:
        row=reference.add(c,fid)
        if not row:
            raise HTTPException(404,"Entri USDA tidak ditemukan.")
        return row


@api.post("/foods/custom",status_code=201)
def custom(body:Food,user=user_dep):
    row=dict(id=uid(),name=body.name,source="user_custom",source_ref="Input pengguna",created_by_user_id=user,
             **{k:getattr(body,k) for k in NUTRIENTS}, fiber_g=body.fiber_g)
    with db(True) as c:
        c.run("""INSERT INTO foods(id,name,source,source_ref,created_by_user_id,calories,carbs_g,protein_g,fat_g,fiber_g)
                 VALUES(?,?,?,?,?,?,?,?,?,?)""",tuple(row.values()))
    return row


def meal_header(c,mid,user):
    row=c.one("SELECT * FROM meal_logs WHERE id=? AND user_id=?",(mid,user))
    if not row:
        raise HTTPException(404,"Catatan tidak ditemukan.")
    return row


def refresh_choices(c,choices):
    for item in choices:
        if item.get("food_id"):
            continue
        food=local_names.resolve(c,item["item_name"],item.get("cooking_method",""))
        if food:
            density={k:food[k] for k in (*NUTRIENTS,"fiber_g")}
            item.update(item_name=food["name"],food_id=food["id"],per_100g=density,
                        data_source_label=food["source"],
                        **{k:round(food[k]*item["weight_g"]/100,2) for k in NUTRIENTS})
    return choices


def meal_view(c,mid,user):
    row=meal_header(c,mid,user)
    choices=json.loads(row.pop("ai_raw_response") or "[]")
    row["has_photo"]=bool(row.pop("photo_key", None))
    row["meal_log_id"]=row["id"]
    row["items"]=c.all("SELECT * FROM meal_log_items WHERE meal_log_id=? ORDER BY id",(mid,))
    if row["status"]=="draft":
        row.update(detected_items=refresh_choices(c,choices),accuracy_label="Estimasi Visual AI + Database Gizi",
                   vision_model_used=row["model"])
    return row


def write_items(c,user,mid,body,candidates):
    total=0
    for item in body.items:
        food_id=item.food_id
        if not food_id and item.candidate is not None and candidates and item.candidate<len(candidates):
            food_id=candidates[item.candidate].get("food_id")
        if not food_id:
            raise HTTPException(422,"Cocokkan bahan dengan katalog sebelum menyimpan.")
        food=c.one("SELECT * FROM foods WHERE id=? AND (created_by_user_id IS NULL OR created_by_user_id=?)",
                   (food_id,user))
        if not food and candidates is not None:
            # Import only after explicit draft confirmation, within the same transaction as logging.
            food=reference.add(c,food_id)
        if not food:
            raise HTTPException(422,"Makanan tidak tersedia.")
        name,source=food["name"],food["source"]
        amounts=[round(food[k]*item.weight_g/100,3) for k in NUTRIENTS]
        fiber = food.get("fiber_g")
        portion_fiber = None if fiber is None else round(fiber*item.weight_g/100,3)
        c.run("""INSERT INTO meal_log_items(id,meal_log_id,food_id,item_name,cooking_method,weight_g,
                 calories,carbs_g,protein_g,fat_g,data_source_label,fiber_g) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
              (uid(),mid,food_id,name,item.cooking_method,item.weight_g,*amounts,source,portion_fiber))
        total+=amounts[0]
    c.run("UPDATE meal_logs SET status='confirmed',meal_type=?,logged_date=?,total_calories=? WHERE id=?",
          (body.meal_type,checked_day(body.logged_date),round(total,2),mid))


@api.post("/meals/manual",status_code=201)
def manual(body:Meal,user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        mid = str(uuid5(NAMESPACE_URL, f"rasa/manual/{user}/{body.request_id}")) if body.request_id else uid()
        if body.request_id and c.one("SELECT id FROM meal_logs WHERE user_id=? AND id=?", (user,mid)):
            return meal_view(c,mid,user)
        c.run("""INSERT INTO meal_logs(id,user_id,logged_date,meal_type,input_method,status)
                 VALUES(?,?,?,?,'manual','confirmed')""",(mid,user,checked_day(body.logged_date),body.meal_type))
        write_items(c,user,mid,body,None)
        return meal_view(c,mid,user)


@api.put("/meals/{mid}/confirm")
def confirm(mid:str,body:Meal,user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        row=meal_header(c,mid,user)
        if row["status"]=="confirmed":
            return meal_view(c,mid,user)
        write_items(c,user,mid,body,refresh_choices(c,json.loads(row["ai_raw_response"])))
        return meal_view(c,mid,user)


@api.get("/meals/{mid}")
def detail(mid:str,user=user_dep):
    with db() as c:
        return meal_view(c,mid,user)


@api.get("/meals/{mid}/photo")
def meal_photo(mid:str,user=user_dep):
    with db() as c:
        key=meal_header(c,mid,user)["photo_key"]
    if not key:
        raise HTTPException(404,"Foto tidak tersedia.")
    data=vision.read_photo(key)
    return Response(data,media_type="image/jpeg",headers={"Cache-Control":"private, no-store"})


@api.delete("/meals/{mid}")
def delete(mid:str,user=user_dep):
    with db(True) as c:
        c.lock_user(user)
        row=meal_header(c,mid,user)
        c.run("DELETE FROM meal_logs WHERE id=?",(mid,))
    if row["photo_key"]:
        vision.remove_photo(row["photo_key"])
    return {"ok":True}


def match(c,item,user):
    name=item.item_name.lower().strip()
    aliases={"nasi":"nasi putih","nasi kukus":"nasi putih","telur ayam rebus":"telur rebus"}
    proposed=aliases.get(name,name)
    for value in (proposed+" "+item.cooking_method.lower(),proposed):
        food=c.one("""SELECT * FROM foods WHERE lower(name)=? AND created_by_user_id IS NULL""",(value.strip(),))
        if food:
            break
    aliases = {
        "oatmeal":"173905","bubur oatmeal":"173905","bubur oat":"173905","oats matang":"173905",
        "oats kering":"169705","dry oats":"169705","oat utuh kering":"169705",
        "telur":"171287","egg":"171287","telur kocok":"171287","scrambled egg":"171287",
        "scrambled eggs":"171287","fried egg":"171287","telur ceplok":"171287",
        "stroberi":"167762","strawberries":"167762","strawberry":"167762",
        "raspberry":"167755","raspberries":"167755","blueberry":"171711","blueberries":"171711",
        "blackberry":"173946","blackberries":"173946","shrimp crackers":"BP045",
        "kerupuk udang":"BP045","greek yogurt nonfat":"170894","nonfat greek yogurt":"170894",
    }
    fid=aliases.get(name)
    if name in {"oatmeal","oats","oat"} and item.cooking_method.lower() in {"dry","raw","kering","mentah"}:
        fid="169705"
    if not food and fid:
        food=c.one("SELECT * FROM foods WHERE id=? AND created_by_user_id IS NULL",(fid,))
    if not food:
        food=local_names.resolve(c,name,item.cooking_method)
    if not food and not item.optional:
        # Resolve the preparation together with the name; a search hint alone is insufficient.
        method=item.cooking_method.strip().lower()
        terms=[item.item_name+" "+method] if method else [item.item_name]
        if not method or reference.normalize(method) in reference.normalize(name).split():
            terms.append(item.item_name)
        preparation={"matang":"cooked","mentah":"raw","segar":"raw","rebus":"boiled",
                     "kukus":"steamed","panggang":"roasted","goreng":"fried"}.get(method,method)
        if item.search_en and preparation and preparation in reference.normalize(item.search_en).split():
            terms.append(item.search_en)
        for term in terms:
            ref_id=reference.exact_id(term)
            if ref_id:
                food=reference.index()[0][ref_id]
                break
    if not food:
        method = item.cooking_method.strip().lower()
        food = c.one("""SELECT * FROM foods WHERE lower(name)=? AND created_by_user_id=?
                     AND (source!='ai_estimate' OR source_ref=?) ORDER BY source DESC LIMIT 1""",
                     (name,user,method))
        if not food:
            fid = str(uuid5(NAMESPACE_URL, json.dumps([user,name,method])))
            estimate = item.per_100g
            c.run("""INSERT INTO foods(id,name,source,source_ref,created_by_user_id,calories,carbs_g,protein_g,fat_g,fiber_g)
                     VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                  (fid,item.item_name,"ai_estimate",method,user,estimate.calories,estimate.carbs_g,
                   estimate.protein_g,estimate.fat_g,estimate.fiber_g))
            food = c.one("SELECT * FROM foods WHERE id=? AND created_by_user_id=?", (fid,user))
    density={k:food[k] if food else None for k in (*NUTRIENTS,"fiber_g")}
    return dict(reference_query=item.search_en or item.item_name,item_name=food["name"] if food else item.item_name,food_id=food["id"] if food else None,
                cooking_method=item.cooking_method,weight_g=item.weight_g,optional=item.optional,
                data_source_label=food["source"] if food else "ai_estimate",per_100g=density,
                **{k:round(food[k]*item.weight_g/100,2) if food else None for k in NUTRIENTS})


@api.post("/meals/scan")
def scan(file:UploadFile=File(...),meal_type:MealType=Form(...),logged_date:date=Form(...), share_with_groq:bool=Form(False), share_with_gemini:bool=Form(False), food_hint:str=Form("",max_length=120), user=user_dep):
    if vision.provider() == "disabled":
        raise HTTPException(503, "Pemindaian foto belum diaktifkan pada hosting ini.")
    if vision.provider() == "groq" and not share_with_groq:
        raise HTTPException(422, "Setujui pengiriman foto ke Groq untuk pemindaian ini.")
    if vision.provider() == "gemini" and not share_with_gemini:
        raise HTTPException(422, "Setujui pengiriman foto ke Google Gemini untuk pemindaian ini.")
    day=checked_day(logged_date)
    raw=file.file.read(2_000_001)
    if len(raw)>2_000_000:
        raise HTTPException(413,"Ukuran foto maksimal 2 MB.")
    image=vision.clean_image(raw)
    usage_day=str(today())
    scan_limit = int(os.getenv("SCAN_LIMIT", "0"))
    if scan_limit > 0:
        with db(True) as c:
            result=c.run("""INSERT INTO scan_usage VALUES(?,?,1) ON CONFLICT(user_id,day) DO UPDATE
                            SET attempts=scan_usage.attempts+1 WHERE scan_usage.attempts<?""",
                         (user,usage_day,scan_limit))
            if not result.rowcount:
                raise HTTPException(429,"Kuota pemindaian harian sudah tercapai.")
    key=None
    try:
        items=vision.detect(image,food_hint) if food_hint.strip() else vision.detect(image)
        mid=uid()
        if not vision.HOSTED or os.getenv("S3_BUCKET"):
            key=f"{user}/{mid}.jpg"
            vision.save_photo(key,image)
        with db(True) as c:
            candidates=[match(c,item,user) for item in items]
            c.run("""INSERT INTO meal_logs(id,user_id,logged_date,meal_type,input_method,status,photo_key,
                     ai_raw_response,model) VALUES(?,?,?,?,'ai_photo','draft',?,?,?)""",
                  (mid,user,day,meal_type,key,json.dumps(candidates),vision.model_name()))
            return meal_view(c,mid,user)
    except Exception:
        if scan_limit > 0:
            with db(True) as c:
                c.run("UPDATE scan_usage SET attempts=attempts-1 WHERE user_id=? AND day=?",(user,usage_day))
        if key:
            vision.remove_photo(key)
        raise


def reminder_settings(c,user):
    row=c.one("SELECT enabled,at_time,dismissed_day FROM intake_reminders WHERE user_id=?",(user,))
    return row or dict(enabled=1,at_time="20:00",dismissed_day=None)


@api.get("/reminders")
def reminder(user=user_dep):
    now=datetime.now(WIB)
    day=str(now.date())
    with db() as c:
        pref=reminder_settings(c,user)
        enabled=bool(pref["enabled"])
        scheduled=datetime.fromisoformat(day+"T"+pref["at_time"]).replace(tzinfo=WIB)
        gaps={}
        if enabled and str(pref["dismissed_day"])!=day:
            target=c.one("""SELECT target_calories AS calories,carbs_g,protein_g,fat_g FROM daily_targets
                            WHERE user_id=? AND effective_date<=? ORDER BY revision DESC LIMIT 1""",(user,day))
            if target:
                sums=c.one("SELECT "+",".join(f"COALESCE(SUM(i.{k}),0) AS {k}" for k in NUTRIENTS)+
                           """ FROM meal_log_items i JOIN meal_logs m ON m.id=i.meal_log_id
                               WHERE m.user_id=? AND m.logged_date=? AND m.status='confirmed'""",(user,day))
                for k in NUTRIENTS:
                    diff=round(target[k]-sums[k],1)
                    if diff>0:
                        gaps[k]=diff
        return dict(enabled=enabled,at_time=pref["at_time"],date=day,owner=user,
                    schedule_at=scheduled.isoformat() if gaps and now<scheduled else None,
                    gaps=gaps if now>=scheduled else {})


@api.put("/reminders")
def change_reminder(body:ReminderSettings,user=user_dep):
    with db(True) as c:
        c.run("""INSERT INTO intake_reminders(user_id,enabled,at_time) VALUES(?,?,?)
                 ON CONFLICT(user_id) DO UPDATE SET enabled=excluded.enabled,at_time=excluded.at_time""",
              (user,int(body.enabled),body.at_time))
    return {"ok":True}


@api.post("/reminders/dismiss")
def dismiss_reminder(user=user_dep):
    with db(True) as c:
        c.run("""INSERT INTO intake_reminders(user_id,dismissed_day) VALUES(?,?)
                 ON CONFLICT(user_id) DO UPDATE SET dismissed_day=excluded.dismissed_day""",(user,str(today())))
    return {"ok":True}


@api.get("/dashboard/daily")
def daily(day:date|None=Query(None,alias="date"),user=user_dep):
    day=day or today()
    with db() as c:
        target=target_view(c.one("""SELECT * FROM daily_targets WHERE user_id=? AND effective_date<=?
                       ORDER BY revision DESC LIMIT 1""",(user,str(day))))
        rows=c.all("""SELECT id FROM meal_logs WHERE user_id=? AND logged_date=?
                      ORDER BY created_at,id""",(user,str(day)))
        all_meals=[meal_view(c,r["id"],user) for r in rows]
        meals=[r for r in all_meals if r["status"]=="confirmed"]
        totals={k:round(sum(i[k] for m in meals for i in m["items"]),2) for k in NUTRIENTS}
        goals={"calories":target["energy"]["target_calories"],**target["macronutrients"]} if target else {}
        week=c.all("""SELECT logged_date,SUM(total_calories) AS calories FROM meal_logs
                      WHERE user_id=? AND status='confirmed' AND logged_date BETWEEN ? AND ?
                      GROUP BY logged_date ORDER BY logged_date""",(user,str(day-timedelta(days=6)),str(day)))
        return dict(progress=calorie_progress(c,user,day),date=day,target=target,consumed=totals,remaining={k:round(v-totals[k],2) for k,v in goals.items()},
                    meals=meals,drafts=[r for r in all_meals if r["status"]=="draft"],week=week)


from .weight import router as weight_router
api.include_router(weight_router)
app.include_router(api)
app.mount("/",StaticFiles(directory=ROOT/"web",html=True),name="website")
