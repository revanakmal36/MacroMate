"""Cloud-synced activity logs, daily wearable metrics, and StrideLab bridge API."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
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


def _normalize_date(val: Any, fallback: str) -> str:
    if not val:
        return fallback
    s = str(val).strip()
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


def get_day_activity_summary(c, user_id: str, d_str: str) -> dict:
    rows = c.all(
        """SELECT * FROM activity_logs
           WHERE user_id=? AND logged_date=?
           ORDER BY created_at DESC, id DESC""",
        (user_id, d_str),
    )
    items = [_serialize_row(r) for r in rows]
    wearable = c.one(
        """SELECT steps, steps_source, recovery_pct, strain, hrv_ms, sleep_pct, sleep_hours, resting_hr, source, updated_at
           FROM daily_wearable_metrics WHERE user_id=? AND logged_date=?""",
        (user_id, d_str),
    )
    total_kcal = sum(int(i["kcal"]) for i in items)
    return {
        "date": d_str,
        "total_kcal": total_kcal,
        "sessions": len(items),
        "items": items,
        "wearable": wearable,
    }


def _upsert_wearable(c, user_id: str, d_str: str, data: dict, source: str):
    keys = ("steps", "steps_source", "recovery_pct", "strain", "hrv_ms", "sleep_pct", "sleep_hours", "resting_hr")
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
               user_id, logged_date, steps, steps_source, recovery_pct, strain, hrv_ms, sleep_pct, sleep_hours, resting_hr, source
           ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(user_id, logged_date) DO UPDATE SET
               steps=excluded.steps,
               steps_source=excluded.steps_source,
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
