"""Cloud-synced activity logs, daily wearable metrics, and StrideLab bridge API."""

from __future__ import annotations

import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from . import auth
from .db import db, uid
from .nutrition import today

router = APIRouter()


class ExerciseMove(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    sets: int = Field(default=3, ge=1, le=30)
    reps: str = Field(default="12 rep", max_length=40)
    weight: float = Field(default=0.0, ge=0, le=500)


class ActivityCreate(BaseModel):
    logged_date: date | None = None
    activity_type: str = Field(min_length=1, max_length=100)
    duration_min: float = Field(gt=0, le=1440)
    intensity_label: str = Field(default="Sedang", max_length=40)
    added_weight_kg: float = Field(default=0.0, ge=0, le=500)
    active_kcal: float = Field(ge=0, le=10000)
    distance_km: float | None = Field(default=None, ge=0, le=500)
    avg_pace: str | None = Field(default=None, max_length=32)
    avg_hr: float | None = Field(default=None, ge=25, le=250)
    cadence_avg: float | None = Field(default=None, ge=0, le=300)
    notes: str = Field(default="", max_length=500)
    moves: list[ExerciseMove] = Field(default_factory=list, max_length=30)
    source: str = Field(default="manual", max_length=32)


class StrideLabImport(BaseModel):
    payload: Any
    logged_date: date | None = None


class LocalSyncPayload(BaseModel):
    days: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)


def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if val == val else None
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(val))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", "."))
    except ValueError:
        return None


def _parse_duration_min(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        v = float(val)
        # Heuristic: > 300 likely seconds from Strava/GPX
        return round(v / 60.0, 1) if v > 300 else round(v, 1)
    s = str(val).strip()
    if not s:
        return None
    # HH:MM:SS or MM:SS
    parts = re.findall(r"\d+", s)
    if ":" in s and len(parts) == 3:
        return round(int(parts[0]) * 60 + int(parts[1]) + int(parts[2]) / 60.0, 1)
    if ":" in s and len(parts) == 2:
        return round(int(parts[0]) + int(parts[1]) / 60.0, 1)
    num = _to_float(s)
    if num is None:
        return None
    return round(num / 60.0, 1) if num > 300 else round(num, 1)



def _resolve_tz(tz_offset_min: int | None = None) -> timezone:
    if tz_offset_min is not None:
        clamped = max(-720, min(840, int(tz_offset_min)))
        return timezone(timedelta(minutes=clamped))
    return timezone(timedelta(hours=7))  # Default WIB (Asia/Jakarta, UTC+7)

def _normalize_date(val: Any, fallback: str, local_tz: timezone | None = None) -> str:
    if not val:
        return fallback
    s = str(val).strip()
    # If full ISO timestamp with time + tz/Z, convert to local timezone first so morning WIB runs don't shift to yesterday UTC
    if "T" in s and (s.endswith("Z") or re.search(r"[+-]\d{2}:?\d{2}$", s)):
        dt = _parse_iso_ts(s)
        if dt is not None:
            return dt.astimezone(local_tz or _resolve_tz()).strftime("%Y-%m-%d")
    m = re.search(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        try:
            date.fromisoformat(m.group(1))
            return m.group(1)
        except ValueError:
            pass
    return fallback


def _serialize_row(r: dict) -> dict:
    try:
        moves = json.loads(r.get("exercises_json") or "[]")
        if not isinstance(moves, list):
            moves = []
    except (ValueError, TypeError):
        moves = []
    return {
        "id": r["id"],
        "logged_date": str(r["logged_date"]),
        "source": r.get("source") or "manual",
        "external_id": r.get("external_id"),
        "type": r["activity_type"],
        "dur": round(float(r.get("duration_min") or 0), 1),
        "intensityLabel": r.get("intensity_label") or "Sedang",
        "distance_km": None if r.get("distance_km") is None else round(float(r["distance_km"]), 2),
        "kcal": round(float(r.get("active_kcal") or 0)),
        "avg_pace": r.get("avg_pace"),
        "avg_hr": None if r.get("avg_hr") is None else round(float(r["avg_hr"]), 1),
        "cadence_avg": None if r.get("cadence_avg") is None else round(float(r["cadence_avg"]), 1),
        "load": round(float(r.get("added_weight_kg") or 0), 1),
        "detail": r.get("notes") or "",
        "moves": moves,
        "stridelab_score": None if r.get("stridelab_score") is None else round(float(r["stridelab_score"]), 1),
    }


def _user_bio_metrics(c, user_id: str) -> tuple[float, float]:
    row = c.one(
        """SELECT b.weight_kg, b.height_cm FROM user_biometrics b JOIN daily_targets t
           ON t.biometric_id=b.id WHERE t.user_id=? AND t.is_active=1""",
        (user_id,),
    )
    w = float(row["weight_kg"]) if row and row.get("weight_kg") else 68.0
    h = float(row["height_cm"]) if row and row.get("height_cm") else 170.0
    return w, h


def _calc_steps_active_kcal(steps: int | None, weight_kg: float, height_cm: float) -> int:
    if not steps or steps <= 0:
        return 0
    stride_m = (height_cm / 100.0) * 0.414
    dist_km = (steps * stride_m) / 1000.0
    walk_min = (dist_km * 1000.0) / (1.34 * 60.0)
    return max(0, round(((3.5 - 1.0) * 3.5 * weight_kg / 200.0) * walk_min))


def get_day_activity_summary(c, user_id: str, d_str: str) -> dict:
    rows = c.all(
        """SELECT * FROM activity_logs
           WHERE user_id=? AND logged_date=?
           ORDER BY created_at DESC, id DESC""",
        (user_id, d_str),
    )
    items = [_serialize_row(r) for r in rows]
    wearable = c.one(
        """SELECT steps, steps_source, active_kcal, recovery_pct, strain, hrv_ms, sleep_pct, sleep_hours, resting_hr, source, updated_at
           FROM daily_wearable_metrics WHERE user_id=? AND logged_date=?""",
        (user_id, d_str),
    )
    weight_kg, height_cm = _user_bio_metrics(c, user_id)
    activity_kcal = sum(int(i["kcal"]) for i in items)

    # Estimate overlapping steps from foot-based workout sessions (Strava/GPX/manual) to avoid double-counting with phone steps
    overlap_steps = 0
    for it in items:
        t_low = str(it.get("type") or "").lower()
        is_run = any(k in t_low for k in ("lari", "run", "jog", "trail", "futsal", "sepak", "basket"))
        is_walk = any(k in t_low for k in ("jalan", "walk", "hik"))
        if not (is_run or is_walk):
            continue
        dist = float(it.get("distance_km") or 0)
        dur = float(it.get("dur") or 0)
        if dist > 0:
            overlap_steps += round(dist * (1280 if is_run else 1380))
        elif dur > 0:
            overlap_steps += round(dur * (145 if is_run else 105))

    steps_kcal = 0
    steps_deduped = False
    if wearable:
        wearable = dict(wearable)
        raw_steps = int(wearable["steps"]) if wearable.get("steps") is not None else 0
        if raw_steps > 0 and overlap_steps > 0:
            net_steps = max(0, raw_steps - overlap_steps)
            steps_kcal = _calc_steps_active_kcal(net_steps, weight_kg, height_cm)
            steps_deduped = True
            wearable["net_steps"] = net_steps
            wearable["overlap_steps"] = min(raw_steps, overlap_steps)
        elif wearable.get("active_kcal") is not None and float(wearable["active_kcal"]) > 0:
            steps_kcal = round(float(wearable["active_kcal"]))
        elif raw_steps > 0:
            steps_kcal = _calc_steps_active_kcal(raw_steps, weight_kg, height_cm)
        wearable["steps_kcal"] = steps_kcal
        wearable["steps_deduped"] = steps_deduped
    total_kcal = activity_kcal + steps_kcal
    recent_rows = c.all(
        """SELECT * FROM activity_logs
           WHERE user_id=? AND logged_date<>?
           ORDER BY logged_date DESC, created_at DESC LIMIT 5""",
        (user_id, d_str),
    )
    recent_items = [_serialize_row(r) for r in recent_rows]
    return {
        "date": d_str,
        "activity_kcal": activity_kcal,
        "steps_kcal": steps_kcal,
        "steps_deduped": steps_deduped,
        "total_kcal": total_kcal,
        "sessions": len(items),
        "items": items,
        "recent_items": recent_items,
        "wearable": wearable,
    }


def _upsert_wearable(c, user_id: str, d_str: str, data: dict, source: str):
    keys = ("steps", "steps_source", "active_kcal", "recovery_pct", "strain", "hrv_ms", "sleep_pct", "sleep_hours", "resting_hr")
    if not any(data.get(k) is not None for k in keys):
        return
    existing = c.one(
        "SELECT * FROM daily_wearable_metrics WHERE user_id=? AND logged_date=?",
        (user_id, d_str),
    )
    merged = {}
    for k in keys:
        merged[k] = data.get(k) if data.get(k) is not None else (existing.get(k) if existing else None)
    c.run(
        """INSERT INTO daily_wearable_metrics(
               user_id, logged_date, steps, steps_source, active_kcal, recovery_pct, strain, hrv_ms, sleep_pct, sleep_hours, resting_hr, source
           ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(user_id, logged_date) DO UPDATE SET
               steps=excluded.steps,
               steps_source=excluded.steps_source,
               active_kcal=excluded.active_kcal,
               recovery_pct=excluded.recovery_pct,
               strain=excluded.strain,
               hrv_ms=excluded.hrv_ms,
               sleep_pct=excluded.sleep_pct,
               sleep_hours=excluded.sleep_hours,
               resting_hr=excluded.resting_hr,
               source=excluded.source,
               updated_at=CURRENT_TIMESTAMP""",
        (
            user_id,
            d_str,
            merged["steps"],
            merged["steps_source"],
            merged["active_kcal"],
            merged["recovery_pct"],
            merged["strain"],
            merged["hrv_ms"],
            merged["sleep_pct"],
            merged["sleep_hours"],
            merged["resting_hr"],
            source,
        ),
    )


def _extract_stridelab_session(raw: dict, fallback_date: str) -> tuple[dict, dict]:
    """Normalize StrideLab JSON (Strava / WHOOP / Smartwatch / generic) into (activity, wearable)."""
    if not isinstance(raw, dict):
        raise HTTPException(422, "Format JSON StrideLab tidak valid.")

    # Unwrap common nested containers
    obj = raw
    for k in ("session", "workout", "activity", "data"):
        if isinstance(raw.get(k), dict) and any(
            x in raw[k] for x in ("name", "title", "distance", "distance_km", "activeBurn", "active_kcal", "calories", "strain")
        ):
            obj = raw[k]
            break

    metrics = obj.get("metrics") if isinstance(obj.get("metrics"), dict) else {}
    whoop = obj.get("whoop") if isinstance(obj.get("whoop"), dict) else {}
    eval_obj = obj.get("evaluation") if isinstance(obj.get("evaluation"), dict) else {}

    def pick(*keys):
        for container in (obj, metrics, whoop, eval_obj, raw):
            for k in keys:
                if k in container and container[k] is not None and container[k] != "":
                    return container[k]
        return None

    src_raw = str(pick("source", "device", "provider", "platform") or "stridelab").strip().lower()
    if "whoop" in src_raw:
        source = "whoop"
    elif "strava" in src_raw:
        source = "strava"
    elif any(w in src_raw for w in ("watch", "garmin", "apple", "samsung", "amazfit", "fitbit")):
        source = "smartwatch"
    else:
        source = "stridelab"

    name = str(pick("name", "title", "activity_type", "workoutName", "activityName") or "").strip()
    if not name:
        name = {
            "whoop": "Sesi WHOOP",
            "strava": "Lari Strava",
            "smartwatch": "Latihan Smartwatch",
        }.get(source, "Sesi StrideLab")
    name = name[:100]

    d_str = _normalize_date(pick("logged_date", "date", "started_at", "startDate", "timestamp"), fallback_date)
    dist = _to_float(pick("distance_km", "distanceKm", "distance"))
    if dist is not None and dist > 250:
        # Meters -> km
        dist = round(dist / 1000.0, 2)

    dur_min = _parse_duration_min(pick("duration_min", "moving_time", "movingTime", "movingTimeSec", "duration", "elapsedTime"))
    if dur_min is None or dur_min <= 0:
        dur_min = 30.0

    kcal = _to_float(pick("active_kcal", "activeBurn", "active_burn", "calories", "kcal", "energy_kcal"))
    if kcal is None or kcal < 0:
        # Estimate conservatively from distance or duration if omitted
        if dist and dist > 0:
            kcal = round(dist * 65.0)
        else:
            kcal = round(dur_min * 7.0)

    pace_raw = pick("avg_pace", "movingPace", "moving_pace", "pace")
    avg_pace = str(pace_raw).strip()[:32] if pace_raw is not None else None

    avg_hr = _to_float(pick("avg_hr", "avgHeartRate", "heartRate", "hrAvg", "avgHr"))
    cadence = _to_float(pick("cadence_avg", "cadenceAvg", "cadence", "avgCadence"))
    score = _to_float(pick("stridelab_score", "score", "qualityScore", "sessionScore"))

    # Wearable daily metrics (WHOOP / steps)
    recovery = _to_float(pick("recovery_pct", "recovery", "recoveryScore"))
    strain = _to_float(pick("strain", "dayStrain", "sessionStrain"))
    hrv = _to_float(pick("hrv_ms", "hrv", "hrvMs"))
    sleep_pct = _to_float(pick("sleep_pct", "sleep", "sleepPerformance"))
    sleep_hours = _to_float(pick("sleep_hours", "sleepHours"))
    resting_hr = _to_float(pick("resting_hr", "restingHr", "rhr"))
    steps_val = _to_float(pick("steps", "dailySteps", "stepCount"))
    steps = int(round(steps_val)) if steps_val is not None and steps_val >= 0 else None

    note_parts = []
    if dist and dist > 0:
        note_parts.append(f"{dist:.2f} km")
    if avg_pace:
        note_parts.append(f"Pace {avg_pace}")
    if cadence:
        note_parts.append(f"Kadens {round(cadence)} lpm")
    if avg_hr:
        note_parts.append(f"HR {round(avg_hr)} bpm")
    if score is not None:
        note_parts.append(f"Skor StrideLab {round(score)}/100")
    if strain is not None:
        note_parts.append(f"Strain {strain:.1f}")
    if recovery is not None:
        note_parts.append(f"Recovery {round(recovery)}%")
    extra_note = str(pick("notes", "detail", "summary", "verdict") or "").strip()
    if extra_note and extra_note not in note_parts:
        note_parts.append(extra_note[:160])

    ext_id = pick("id", "external_id", "sessionId", "activityId")
    if ext_id is not None:
        external_id = str(ext_id).strip()[:100]
    else:
        sig = f"{source}|{d_str}|{name.lower()}|{round(dur_min,1)}|{round(kcal)}|{dist or 0}"
        external_id = "sl-" + hashlib.sha1(sig.encode("utf-8")).hexdigest()[:16]

    intensity = "Berat" if (strain and strain >= 14) or (avg_hr and avg_hr >= 155) else ("Ringan" if dur_min < 20 and kcal < 120 else "Sedang")

    act = {
        "logged_date": d_str,
        "source": source,
        "external_id": external_id,
        "activity_type": name,
        "duration_min": round(min(1440.0, max(1.0, dur_min)), 1),
        "intensity_label": intensity,
        "distance_km": None if dist is None else round(min(500.0, max(0.0, dist)), 2),
        "active_kcal": round(min(10000.0, max(0.0, kcal)), 1),
        "avg_pace": avg_pace,
        "avg_hr": None if avg_hr is None else round(min(250.0, max(25.0, avg_hr)), 1),
        "cadence_avg": None if cadence is None else round(min(300.0, max(0.0, cadence)), 1),
        "added_weight_kg": 0.0,
        "notes": " · ".join(note_parts)[:500],
        "exercises_json": "[]",
        "stridelab_score": None if score is None else round(min(100.0, max(0.0, score)), 1),
    }
    wearable = {
        "steps": steps,
        "steps_source": source if steps is not None else None,
        "recovery_pct": None if recovery is None else round(min(100.0, max(0.0, recovery)), 1),
        "strain": None if strain is None else round(min(21.0, max(0.0, strain)), 2),
        "hrv_ms": None if hrv is None else round(min(300.0, max(5.0, hrv)), 1),
        "sleep_pct": None if sleep_pct is None else round(min(100.0, max(0.0, sleep_pct)), 1),
        "sleep_hours": None if sleep_hours is None else round(min(24.0, max(0.0, sleep_hours)), 2),
        "resting_hr": None if resting_hr is None else round(min(150.0, max(30.0, resting_hr)), 1),
    }
    return act, wearable


@router.get("/activities")
def list_activities(day: date | None = Query(None, alias="date"), user=Depends(auth.current)):
    d_str = str(day or today())
    with db() as c:
        return get_day_activity_summary(c, user, d_str)


@router.post("/activities", status_code=201)
def create_activity(body: ActivityCreate, user=Depends(auth.current)):
    d_str = str(body.logged_date or today())
    aid = uid()
    moves_json = json.dumps([m.model_dump() for m in body.moves])
    with db(True) as c:
        c.run(
            """INSERT INTO activity_logs(
                   id, user_id, logged_date, source, external_id, activity_type, duration_min,
                   intensity_label, distance_km, active_kcal, avg_pace, avg_hr, cadence_avg,
                   added_weight_kg, notes, exercises_json, stridelab_score
               ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                aid,
                user,
                d_str,
                body.source.strip().lower()[:32] or "manual",
                None,
                body.activity_type.strip()[:100],
                round(float(body.duration_min), 1),
                body.intensity_label.strip()[:40],
                body.distance_km,
                round(float(body.active_kcal), 1),
                body.avg_pace,
                body.avg_hr,
                body.cadence_avg,
                round(float(body.added_weight_kg), 1),
                body.notes.strip()[:500],
                moves_json,
                None,
            ),
        )
        summary = get_day_activity_summary(c, user, d_str)
    return {"id": aid, **summary}


@router.delete("/activities/{aid}")
def delete_activity(aid: str, day: date | None = Query(None, alias="date"), user=Depends(auth.current)):
    with db(True) as c:
        existing = c.one("SELECT id, logged_date FROM activity_logs WHERE id=? AND user_id=?", (aid, user))
        if not existing:
            raise HTTPException(404, "Catatan aktivitas tidak ditemukan.")
        c.run("DELETE FROM activity_logs WHERE id=? AND user_id=?", (aid, user))
        d_str = str(day or existing["logged_date"])
        return {"ok": True, **get_day_activity_summary(c, user, d_str)}


@router.post("/activities/import-stridelab", status_code=201)
def import_stridelab(body: StrideLabImport, user=Depends(auth.current)):
    fallback_date = str(body.logged_date or today())
    raw_payload = body.payload
    if isinstance(raw_payload, str):
        try:
            raw_payload = json.loads(raw_payload)
        except ValueError:
            raise HTTPException(422, "Teks yang ditempel bukan JSON StrideLab yang valid.")

    sessions_raw = raw_payload if isinstance(raw_payload, list) else (
        raw_payload.get("sessions") if isinstance(raw_payload, dict) and isinstance(raw_payload.get("sessions"), list) else [raw_payload]
    )
    if not sessions_raw:
        raise HTTPException(422, "Tidak ada sesi latihan di dalam data JSON StrideLab.")

    imported = 0
    updated = 0
    last_date = fallback_date
    with db(True) as c:
        for raw_item in sessions_raw[:20]:
            act, wearable = _extract_stridelab_session(raw_item, fallback_date)
            last_date = act["logged_date"]
            dup = c.one(
                "SELECT id FROM activity_logs WHERE user_id=? AND source=? AND external_id=?",
                (user, act["source"], act["external_id"]),
            )
            if dup:
                c.run(
                    """UPDATE activity_logs SET
                           logged_date=?, activity_type=?, duration_min=?, intensity_label=?,
                           distance_km=?, active_kcal=?, avg_pace=?, avg_hr=?, cadence_avg=?,
                           notes=?, stridelab_score=?
                       WHERE id=?""",
                    (
                        act["logged_date"], act["activity_type"], act["duration_min"], act["intensity_label"],
                        act["distance_km"], act["active_kcal"], act["avg_pace"], act["avg_hr"], act["cadence_avg"],
                        act["notes"], act["stridelab_score"], dup["id"],
                    ),
                )
                updated += 1
            else:
                c.run(
                    """INSERT INTO activity_logs(
                           id, user_id, logged_date, source, external_id, activity_type, duration_min,
                           intensity_label, distance_km, active_kcal, avg_pace, avg_hr, cadence_avg,
                           added_weight_kg, notes, exercises_json, stridelab_score
                       ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        uid(), user, act["logged_date"], act["source"], act["external_id"],
                        act["activity_type"], act["duration_min"], act["intensity_label"],
                        act["distance_km"], act["active_kcal"], act["avg_pace"], act["avg_hr"],
                        act["cadence_avg"], act["added_weight_kg"], act["notes"],
                        act["exercises_json"], act["stridelab_score"],
                    ),
                )
                imported += 1
            _upsert_wearable(c, user, act["logged_date"], wearable, act["source"])
        summary = get_day_activity_summary(c, user, last_date)
    return {"imported": imported, "updated": updated, **summary}


@router.post("/activities/sync-local")
def sync_local_activities(body: LocalSyncPayload, user=Depends(auth.current)):
    """One-time migration of legacy browser localStorage activities into Neon PostgreSQL."""
    migrated = 0
    with db(True) as c:
        for d_key, items in (body.days or {}).items():
            d_str = _normalize_date(d_key, str(today()))
            if not isinstance(items, list):
                continue
            for idx, item in enumerate(items[:30]):
                if not isinstance(item, dict):
                    continue
                act_type = str(item.get("type") or "Aktivitas").strip()[:100]
                dur = max(1.0, float(_to_float(item.get("dur")) or 30.0))
                kcal = max(0.0, float(_to_float(item.get("kcal")) or 0.0))
                load = max(0.0, float(_to_float(item.get("load")) or 0.0))
                detail = str(item.get("detail") or "").strip()[:500]
                intensity = str(item.get("intensityLabel") or "Sedang").strip()[:40]
                moves = item.get("moves") if isinstance(item.get("moves"), list) else []
                sig = f"local|{d_str}|{act_type}|{dur}|{kcal}|{detail}|{idx}"
                ext_id = "loc-" + hashlib.sha1(sig.encode("utf-8")).hexdigest()[:16]
                if c.one("SELECT id FROM activity_logs WHERE user_id=? AND source='manual' AND external_id=?", (user, ext_id)):
                    continue
                c.run(
                    """INSERT INTO activity_logs(
                           id, user_id, logged_date, source, external_id, activity_type, duration_min,
                           intensity_label, active_kcal, added_weight_kg, notes, exercises_json
                       ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (uid(), user, d_str, "manual", ext_id, act_type, dur, intensity, kcal, load, detail, json.dumps(moves)),
                )
                migrated += 1
    return {"ok": True, "migrated": migrated}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def _parse_iso_ts(text: str | None) -> datetime | None:
    if not text:
        return None
    s = text.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _sport_met(sport_raw: str) -> tuple[str, float]:
    low = (sport_raw or "").strip().lower()
    if any(k in low for k in ("run", "lari", "jog")):
        return ("Lari", 9.5)
    if any(k in low for k in ("cycl", "bik", "rid", "sepeda")):
        return ("Bersepeda", 7.5)
    if any(k in low for k in ("walk", "jalan")):
        return ("Jalan cepat", 4.3)
    if any(k in low for k in ("hik", "trail")):
        return ("Hiking", 6.5)
    if any(k in low for k in ("swim", "renang")):
        return ("Renang", 8.5)
    if any(k in low for k in ("weight", "strength", "gym", "beban")):
        return ("Latihan beban", 5.5)
    return ("Latihan GPS", 6.5)


def _fmt_pace_km(dist_km: float, dur_min: float) -> str | None:
    if dist_km < 0.1 or dur_min <= 0:
        return None
    sec_per_km = (dur_min * 60.0) / dist_km
    if sec_per_km < 120 or sec_per_km > 1800:
        return None
    m = int(sec_per_km // 60)
    s = int(round(sec_per_km % 60))
    if s == 60:
        m += 1
        s = 0
    return f"{m}:{s:02d} /km"


def _user_weight_kg(c, user_id: str) -> float:
    row = c.one(
        """SELECT b.weight_kg FROM user_biometrics b JOIN daily_targets t
           ON t.biometric_id=b.id WHERE t.user_id=? AND t.is_active=1""",
        (user_id,),
    )
    return float(row["weight_kg"]) if row and row.get("weight_kg") else 68.0



_FORBIDDEN_MAGIC = (b"MZ", b"\x7fELF", b"PK\x03\x04", b"%PDF", b"\xca\xfe\xba\xbe", b"#!")
_UNSAFE_XML_RE = re.compile(rb"<!\s*(?:doctype|entity|element|attlist)|<\s*script\b", re.IGNORECASE)


def _assert_safe_upload(raw: bytes, kind: str) -> None:
    """Reject executables, archives, null-byte polyglots, XXE, XML bombs, and embedded scripts."""
    if not raw or b"\x00" in raw:
        raise HTTPException(422, "File ditolak karena mengandung konten biner tidak valid.")
    head = raw.lstrip()[:16]
    if any(head.startswith(sig) for sig in _FORBIDDEN_MAGIC):
        raise HTTPException(422, "Format file tidak diizinkan demi keamanan.")
    if kind == "xml":
        if len(raw) > 5_000_000:
            raise HTTPException(413, "Ukuran file GPX/TCX maksimal 5 MB.")
        if _UNSAFE_XML_RE.search(raw):
            raise HTTPException(422, "File XML ditolak karena mengandung deklarasi DOCTYPE/ENTITY atau skrip tidak aman.")
    elif kind == "json":
        if len(raw) > 2_000_000:
            raise HTTPException(413, "Ukuran file JSON maksimal 2 MB.")


def parse_gpx_bytes(raw: bytes, fallback_date: str, weight_kg: float = 68.0, local_tz: timezone | None = None) -> dict:
    _assert_safe_upload(raw, "xml")
    try:
        root_el = ET.fromstring(raw)
    except ET.ParseError:
        raise HTTPException(422, "File GPX tidak valid atau rusak.")

    name = ""
    sport_raw = ""
    pts: list[tuple[float, float, float | None, datetime | None, float | None, float | None]] = []

    for el in root_el.iter():
        tag = _strip_ns(el.tag)
        if tag == "name" and not name and (el.text or "").strip():
            name = el.text.strip()[:100]
        elif tag == "type" and not sport_raw and (el.text or "").strip():
            sport_raw = el.text.strip()
        elif tag == "trkpt":
            try:
                lat = float(el.attrib["lat"])
                lon = float(el.attrib["lon"])
            except (KeyError, ValueError):
                continue
            ele = None
            ts = None
            hr = None
            cad = None
            for child in el.iter():
                ctag = _strip_ns(child.tag)
                ctext = (child.text or "").strip()
                if not ctext:
                    continue
                if ctag == "ele" and ele is None:
                    ele = _to_float(ctext)
                elif ctag == "time" and ts is None:
                    ts = _parse_iso_ts(ctext)
                elif ctag in ("hr", "heartrate", "heart_rate") and hr is None:
                    hr = _to_float(ctext)
                elif ctag in ("cad", "cadence", "runcadence") and cad is None:
                    cad = _to_float(ctext)
            pts.append((lat, lon, ele, ts, hr, cad))

    if len(pts) < 2:
        raise HTTPException(422, "File GPX tidak memiliki titik rute (trkpt) yang cukup.")

    dist_km = 0.0
    elev_gain = 0.0
    moving_sec = 0.0
    hrs: list[float] = []
    cads: list[float] = []
    first_ts = None

    for idx, (lat, lon, ele, ts, hr, cad) in enumerate(pts):
        if ts and first_ts is None:
            first_ts = ts
        if hr and 30 <= hr <= 240:
            hrs.append(hr)
        if cad and cad > 0:
            cads.append(cad)
        if idx > 0:
            p_lat, p_lon, p_ele, p_ts, _, _ = pts[idx - 1]
            step_km = _haversine_km(p_lat, p_lon, lat, lon)
            if step_km < 1.0:  # ignore GPS teleport glitches
                dist_km += step_km
            if ele is not None and p_ele is not None and (ele - p_ele) > 0.5 and (ele - p_ele) < 50:
                elev_gain += (ele - p_ele)
            if ts and p_ts:
                dt = (ts - p_ts).total_seconds()
                if 0 < dt <= 120:
                    moving_sec += dt

    if moving_sec <= 0 and first_ts and pts[-1][3]:
        moving_sec = max(60.0, (pts[-1][3] - first_ts).total_seconds())
    dur_min = round(max(1.0, moving_sec / 60.0), 1) if moving_sec > 0 else round(max(10.0, dist_km * 7.5), 1)

    sport_label, met = _sport_met(sport_raw or name)
    title = name or sport_label
    logged_date = first_ts.astimezone(local_tz or _resolve_tz()).strftime("%Y-%m-%d") if first_ts else fallback_date
    kcal = round(max(1.0, met * weight_kg * (dur_min / 60.0)), 1)
    avg_hr = round(sum(hrs) / len(hrs), 1) if hrs else None
    cad_avg = round(sum(cads) / len(cads), 1) if cads else None
    if cad_avg is not None and sport_label == "Lari" and cad_avg < 115:
        cad_avg = round(cad_avg * 2.0, 1)
    pace = _fmt_pace_km(dist_km, dur_min) if sport_label in ("Lari", "Jalan cepat", "Hiking") else None

    parts = [f"{dist_km:.2f} km"]
    if pace:
        parts.append(f"Pace {pace}")
    if cad_avg:
        parts.append(f"Kadens {round(cad_avg)} lpm")
    if avg_hr:
        parts.append(f"HR {round(avg_hr)} bpm")
    if elev_gain >= 10:
        parts.append(f"Elev +{round(elev_gain)} m")

    sig = f"gpx|{logged_date}|{title.lower()}|{round(dist_km,2)}|{round(dur_min,1)}"
    ext_id = "gpx-" + hashlib.sha1(sig.encode("utf-8")).hexdigest()[:16]
    intensity = "Berat" if (avg_hr and avg_hr >= 158) or met >= 9.0 else ("Ringan" if met <= 4.5 else "Sedang")
    return {
        "logged_date": logged_date,
        "source": "gpx",
        "external_id": ext_id,
        "activity_type": title[:100],
        "duration_min": dur_min,
        "intensity_label": intensity,
        "distance_km": round(dist_km, 2),
        "active_kcal": kcal,
        "avg_pace": pace,
        "avg_hr": avg_hr,
        "cadence_avg": cad_avg,
        "added_weight_kg": 0.0,
        "notes": " · ".join(parts)[:500],
        "exercises_json": "[]",
        "stridelab_score": None,
    }


def parse_tcx_bytes(raw: bytes, fallback_date: str, weight_kg: float = 68.0, local_tz: timezone | None = None) -> dict:
    _assert_safe_upload(raw, "xml")
    try:
        root_el = ET.fromstring(raw)
    except ET.ParseError:
        raise HTTPException(422, "File TCX tidak valid atau rusak.")

    sport_raw = ""
    start_id = ""
    total_sec = 0.0
    total_dist_m = 0.0
    total_kcal = 0.0
    hrs: list[float] = []
    cads: list[float] = []

    for el in root_el.iter():
        tag = _strip_ns(el.tag)
        if tag == "activity" and not sport_raw:
            sport_raw = el.attrib.get("Sport") or ""
        elif tag == "id" and not start_id and (el.text or "").strip():
            start_id = el.text.strip()
        elif tag == "lap":
            for child in el:
                ctag = _strip_ns(child.tag)
                if ctag == "totaltimeseconds":
                    total_sec += _to_float(child.text) or 0.0
                elif ctag == "distancemeters":
                    total_dist_m += _to_float(child.text) or 0.0
                elif ctag == "calories":
                    total_kcal += _to_float(child.text) or 0.0
                elif ctag == "averageheartratebpm":
                    for sub in child.iter():
                        if _strip_ns(sub.tag) == "value":
                            v = _to_float(sub.text)
                            if v and 30 <= v <= 240:
                                hrs.append(v)
                elif ctag == "cadence":
                    v = _to_float(child.text)
                    if v and v > 0:
                        cads.append(v)
        elif tag == "trackpoint":
            for child in el.iter():
                ctag = _strip_ns(child.tag)
                if ctag == "heartratebpm":
                    for sub in child.iter():
                        if _strip_ns(sub.tag) == "value":
                            v = _to_float(sub.text)
                            if v and 30 <= v <= 240:
                                hrs.append(v)
                elif ctag in ("cadence", "runcadence"):
                    v = _to_float(child.text)
                    if v and v > 0:
                        cads.append(v)

    if total_sec <= 0 and total_dist_m <= 0 and total_kcal <= 0:
        raise HTTPException(422, "File TCX tidak berisi data sesi latihan (Lap/Trackpoint).")

    sport_label, met = _sport_met(sport_raw)
    dur_min = round(max(1.0, total_sec / 60.0), 1) if total_sec > 0 else 30.0
    dist_km = round(total_dist_m / 1000.0, 2) if total_dist_m > 0 else None
    kcal = round(total_kcal, 1) if total_kcal > 0 else round(max(1.0, met * weight_kg * (dur_min / 60.0)), 1)
    logged_date = _normalize_date(start_id, fallback_date, local_tz=local_tz)
    avg_hr = round(sum(hrs) / len(hrs), 1) if hrs else None
    cad_avg = round(sum(cads) / len(cads), 1) if cads else None
    if cad_avg is not None and sport_label == "Lari" and cad_avg < 115:
        cad_avg = round(cad_avg * 2.0, 1)
    pace = _fmt_pace_km(dist_km, dur_min) if (dist_km and sport_label in ("Lari", "Jalan cepat", "Hiking")) else None

    parts = []
    if dist_km:
        parts.append(f"{dist_km:.2f} km")
    if pace:
        parts.append(f"Pace {pace}")
    if cad_avg:
        parts.append(f"Kadens {round(cad_avg)} lpm")
    if avg_hr:
        parts.append(f"HR {round(avg_hr)} bpm")

    sig = f"tcx|{logged_date}|{sport_label.lower()}|{dist_km or 0}|{round(dur_min,1)}|{round(kcal)}"
    ext_id = "tcx-" + hashlib.sha1(sig.encode("utf-8")).hexdigest()[:16]
    intensity = "Berat" if (avg_hr and avg_hr >= 158) or met >= 9.0 else ("Ringan" if met <= 4.5 else "Sedang")
    return {
        "logged_date": logged_date,
        "source": "tcx",
        "external_id": ext_id,
        "activity_type": f"{sport_label} (TCX)",
        "duration_min": dur_min,
        "intensity_label": intensity,
        "distance_km": dist_km,
        "active_kcal": kcal,
        "avg_pace": pace,
        "avg_hr": avg_hr,
        "cadence_avg": cad_avg,
        "added_weight_kg": 0.0,
        "notes": " · ".join(parts)[:500],
        "exercises_json": "[]",
        "stridelab_score": None,
    }


@router.post("/activities/import-file", status_code=201)
async def import_activity_file(
    file: UploadFile = File(...),
    logged_date: str | None = Form(None),
    tz_offset_min: int | None = Form(None),
    user=Depends(auth.current),
):
    raw = await file.read(10_000_001)
    if not raw or len(raw) > 10_000_000:
        raise HTTPException(413, "Ukuran file maksimal 10 MB.")
    fname = (file.filename or "").lower()
    fallback = _normalize_date(logged_date, str(today()))

    if fname.endswith(".json") or raw.lstrip().startswith((b"{", b"[")):
        _assert_safe_upload(raw, "json")
        try:
            parsed = json.loads(raw.decode("utf-8-sig"))
        except Exception:
            raise HTTPException(422, "File JSON tidak dapat dibaca.")
        return import_stridelab(StrideLabImport(payload=parsed, logged_date=date.fromisoformat(fallback)), user=user)

    with db(True) as c:
        weight_kg = _user_weight_kg(c, user)
        if fname.endswith(".tcx") or b"TrainingCenterDatabase" in raw[:800]:
            act = parse_tcx_bytes(raw, fallback, weight_kg, local_tz=_resolve_tz(tz_offset_min))
        elif fname.endswith(".gpx") or b"<gpx" in raw[:800].lower():
            act = parse_gpx_bytes(raw, fallback, weight_kg, local_tz=_resolve_tz(tz_offset_min))
        else:
            raise HTTPException(422, "Format file belum didukung. Gunakan file .GPX, .TCX, atau .JSON StrideLab.")

        dup = c.one(
            "SELECT id FROM activity_logs WHERE user_id=? AND source=? AND external_id=?",
            (user, act["source"], act["external_id"]),
        )
        imported, updated = 0, 0
        if dup:
            c.run(
                """UPDATE activity_logs SET
                       logged_date=?, activity_type=?, duration_min=?, intensity_label=?,
                       distance_km=?, active_kcal=?, avg_pace=?, avg_hr=?, cadence_avg=?, notes=?
                   WHERE id=?""",
                (
                    act["logged_date"], act["activity_type"], act["duration_min"], act["intensity_label"],
                    act["distance_km"], act["active_kcal"], act["avg_pace"], act["avg_hr"], act["cadence_avg"],
                    act["notes"], dup["id"],
                ),
            )
            updated = 1
        else:
            c.run(
                """INSERT INTO activity_logs(
                       id, user_id, logged_date, source, external_id, activity_type, duration_min,
                       intensity_label, distance_km, active_kcal, avg_pace, avg_hr, cadence_avg,
                       added_weight_kg, notes, exercises_json, stridelab_score
                   ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    uid(), user, act["logged_date"], act["source"], act["external_id"],
                    act["activity_type"], act["duration_min"], act["intensity_label"],
                    act["distance_km"], act["active_kcal"], act["avg_pace"], act["avg_hr"],
                    act["cadence_avg"], act["added_weight_kg"], act["notes"],
                    act["exercises_json"], act["stridelab_score"],
                ),
            )
            imported = 1
        summary = get_day_activity_summary(c, user, act["logged_date"])
    return {"imported": imported, "updated": updated, "format": act["source"].upper(), **summary}


class HealthSyncWorkout(BaseModel):
    external_id: str | None = Field(default=None, max_length=120)
    activity_type: str = Field(min_length=1, max_length=100)
    logged_date: date | None = None
    duration_min: float = Field(gt=0, le=1440)
    active_kcal: float = Field(default=0.0, ge=0, le=10000)
    distance_km: float | None = Field(default=None, ge=0, le=500)
    avg_hr: float | None = Field(default=None, ge=25, le=250)
    notes: str = Field(default="", max_length=500)


class HealthSyncPayload(BaseModel):
    source: str = Field(default="health_connect", max_length=32)
    logged_date: date | None = None
    steps: int | None = Field(default=None, ge=0, le=250000)
    active_kcal: float | None = Field(default=None, ge=0, le=20000)
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    sleep_pct: float | None = Field(default=None, ge=0, le=100)
    resting_hr: float | None = Field(default=None, ge=25, le=180)
    hrv_ms: float | None = Field(default=None, ge=5, le=300)
    workouts: list[HealthSyncWorkout] = Field(default_factory=list, max_length=30)


def _normalize_health_source(raw: str | None) -> str:
    s = (raw or "").strip().lower()
    if any(k in s for k in ("apple", "healthkit", "ios")):
        return "apple_health"
    return "health_connect"


@router.post("/activities/sync-health")
def sync_native_health(body: HealthSyncPayload, user=Depends(auth.current)):
    """Free native health sync for Google Health Connect (Android) and Apple HealthKit (iOS)."""
    source = _normalize_health_source(body.source)
    d_str = str(body.logged_date or today())
    synced = 0
    updated = 0

    with db(True) as c:
        weight_kg = _user_weight_kg(c, user)
        wearable_data = {
            "steps": body.steps,
            "steps_source": source if body.steps is not None else None,
            "active_kcal": None if body.active_kcal is None else round(float(body.active_kcal), 1),
            "sleep_hours": None if body.sleep_hours is None else round(float(body.sleep_hours), 2),
            "sleep_pct": None if body.sleep_pct is None else round(float(body.sleep_pct), 1),
            "resting_hr": None if body.resting_hr is None else round(float(body.resting_hr), 1),
            "hrv_ms": None if body.hrv_ms is None else round(float(body.hrv_ms), 1),
        }
        _upsert_wearable(c, user, d_str, wearable_data, source)

        for w in body.workouts:
            w_date = str(w.logged_date or d_str)
            title = w.activity_type.strip()[:100]
            sport_label, met = _sport_met(title)
            dur_min = round(min(1440.0, max(1.0, float(w.duration_min))), 1)
            kcal = round(float(w.active_kcal), 1)
            if kcal <= 0:
                kcal = round(max(1.0, met * weight_kg * (dur_min / 60.0)), 1)
            dist_km = None if w.distance_km is None else round(float(w.distance_km), 2)
            avg_hr = None if w.avg_hr is None else round(float(w.avg_hr), 1)
            pace = _fmt_pace_km(dist_km, dur_min) if (dist_km and sport_label in ("Lari", "Jalan cepat", "Hiking")) else None

            note_parts = []
            if dist_km and dist_km > 0:
                note_parts.append(f"{dist_km:.2f} km")
            if pace:
                note_parts.append(f"Pace {pace}")
            if avg_hr:
                note_parts.append(f"HR {round(avg_hr)} bpm")
            if w.notes.strip():
                note_parts.append(w.notes.strip()[:200])
            notes = " · ".join(note_parts)[:500]

            if w.external_id and w.external_id.strip():
                ext_id = w.external_id.strip()[:100]
            else:
                sig = f"{source}|{w_date}|{title.lower()}|{dur_min}|{round(kcal)}|{dist_km or 0}"
                ext_id = ("ah-" if source == "apple_health" else "hc-") + hashlib.sha1(sig.encode("utf-8")).hexdigest()[:16]

            intensity = "Berat" if (avg_hr and avg_hr >= 158) or met >= 9.0 else ("Ringan" if met <= 4.5 else "Sedang")
            dup = c.one(
                "SELECT id FROM activity_logs WHERE user_id=? AND source=? AND external_id=?",
                (user, source, ext_id),
            )
            if dup:
                c.run(
                    """UPDATE activity_logs SET
                           logged_date=?, activity_type=?, duration_min=?, intensity_label=?,
                           distance_km=?, active_kcal=?, avg_pace=?, avg_hr=?, notes=?
                       WHERE id=?""",
                    (w_date, title, dur_min, intensity, dist_km, kcal, pace, avg_hr, notes, dup["id"]),
                )
                updated += 1
            else:
                c.run(
                    """INSERT INTO activity_logs(
                           id, user_id, logged_date, source, external_id, activity_type, duration_min,
                           intensity_label, distance_km, active_kcal, avg_pace, avg_hr, cadence_avg,
                           added_weight_kg, notes, exercises_json, stridelab_score
                       ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        uid(), user, w_date, source, ext_id, title, dur_min, intensity,
                        dist_km, kcal, pace, avg_hr, None, 0.0, notes, "[]", None,
                    ),
                )
                synced += 1

        summary = get_day_activity_summary(c, user, d_str)
    synced_dates = sorted({str(w.logged_date or d_str) for w in body.workouts})
    return {"ok": True, "source": source, "synced": synced, "updated": updated, "synced_dates": synced_dates, **summary}
