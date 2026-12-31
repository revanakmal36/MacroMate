"""Strava OAuth 2.0, token refresh, automatic activity sync, and webhook receiver."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from . import auth
from .activities import get_day_activity_summary
from .db import db, uid
from .nutrition import WIB, today

router = APIRouter()
logger = logging.getLogger("uvicorn.error")

STRAVA_AUTH_URL = "https://www.strava.com/oauth/authorize"
STRAVA_TOKEN_URL = "https://www.strava.com/oauth/token"
STRAVA_API_BASE = "https://www.strava.com/api/v3"

SPORT_LABELS = {
    "Run": ("Lari", 9.5),
    "TrailRun": ("Lari trail", 10.0),
    "VirtualRun": ("Lari treadmill", 9.0),
    "Walk": ("Jalan cepat", 4.3),
    "Hike": ("Hiking", 6.5),
    "Ride": ("Bersepeda", 7.5),
    "VirtualRide": ("Sepeda statis", 7.2),
    "GravelRide": ("Bersepeda gravel", 8.0),
    "Swim": ("Renang", 8.5),
    "WeightTraining": ("Latihan beban", 5.5),
    "Workout": ("Workout", 6.0),
    "Crossfit": ("CrossFit / HIIT", 8.5),
    "Yoga": ("Yoga", 3.0),
    "Soccer": ("Futsal / Sepak bola", 8.0),
    "Badminton": ("Badminton", 6.5),
}


def _strava_creds() -> tuple[str, str]:
    cid = (os.getenv("STRAVA_CLIENT_ID") or "").strip()
    csec = (os.getenv("STRAVA_CLIENT_SECRET") or "").strip()
    return cid, csec


def _signing_key() -> bytes:
    raw = (os.getenv("SECRET_KEY") or os.getenv("JWT_SECRET") or os.getenv("STRAVA_CLIENT_SECRET") or "vibefuel-dev-key").encode("utf-8")
    return hashlib.sha256(raw).digest()


def _sign_state(user_id: str) -> str:
    payload = json.dumps({"u": user_id, "t": int(time.time())}, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    sig = hmac.new(_signing_key(), b64.encode("ascii"), hashlib.sha256).hexdigest()[:24]
    return f"{b64}.{sig}"


def _verify_state(state: str) -> str:
    try:
        b64, sig = state.split(".", 1)
        expected = hmac.new(_signing_key(), b64.encode("ascii"), hashlib.sha256).hexdigest()[:24]
        if not hmac.compare_digest(sig, expected):
            raise ValueError("Invalid signature")
        pad = "=" * (-len(b64) % 4)
        data = json.loads(base64.urlsafe_b64decode(b64 + pad).decode("utf-8"))
        if int(time.time()) - int(data["t"]) > 900:
            raise ValueError("State expired")
        return str(data["u"])
    except Exception:
        raise HTTPException(400, "Sesi otorisasi Strava tidak valid atau sudah kedaluwarsa. Coba hubungkan ulang.")


def _redirect_uri(request: Request) -> str:
    explicit = (os.getenv("STRAVA_REDIRECT_URI") or "").strip()
    if explicit:
        return explicit
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme or "https"
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{proto}://{host}/api/integrations/strava/callback"


def _format_pace(distance_m: float, moving_sec: float) -> str | None:
    if distance_m < 100 or moving_sec <= 0:
        return None
    sec_per_km = moving_sec / (distance_m / 1000.0)
    if sec_per_km < 120 or sec_per_km > 1800:
        return None
    mins = int(sec_per_km // 60)
    secs = int(round(sec_per_km % 60))
    if secs == 60:
        mins += 1
        secs = 0
    return f"{mins}:{secs:02d} /km"


def _user_weight_kg(c, user_id: str) -> float:
    row = c.one(
        """SELECT b.weight_kg FROM user_biometrics b JOIN daily_targets t
           ON t.biometric_id=b.id WHERE t.user_id=? AND t.is_active=1""",
        (user_id,),
    )
    return float(row["weight_kg"]) if row and row.get("weight_kg") else 68.0


def _map_strava_activity(act: dict, weight_kg: float) -> dict:
    sport = str(act.get("sport_type") or act.get("type") or "Workout")
    label, met = SPORT_LABELS.get(sport, (sport, 6.0))
    title = (act.get("name") or label).strip()[:100]
    moving_sec = float(act.get("moving_time") or act.get("elapsed_time") or 0.0)
    dur_min = round(max(1.0, moving_sec / 60.0), 1)
    dist_m = float(act.get("distance") or 0.0)
    dist_km = round(dist_m / 1000.0, 2) if dist_m > 0 else None

    # Local date in WIB
    start_local = str(act.get("start_date_local") or act.get("start_date") or "")
    if len(start_local) >= 10 and start_local[4] == "-" and start_local[7] == "-":
        logged_date = start_local[:10]
    else:
        logged_date = str(today())

    # Calories: prefer Strava explicit calories/kilojoules, fallback to MET formula
    kcal = None
    if act.get("calories") is not None and float(act["calories"]) > 0:
        kcal = float(act["calories"])
    elif act.get("kilojoules") is not None and float(act["kilojoules"]) > 0:
        # Cycling mechanical kJ ~ kcal burned (human efficiency ~24%)
        kcal = float(act["kilojoules"])
    else:
        kcal = ((max(1.8, met) - 1.0) * 3.5 * weight_kg / 200.0) * dur_min
    kcal = round(max(0.0, min(10000.0, kcal)), 1)

    avg_hr = float(act["average_heartrate"]) if act.get("average_heartrate") else None
    cad_raw = float(act["average_cadence"]) if act.get("average_cadence") else None
    # Strava reports running cadence per foot (half of spm)
    if cad_raw is not None and "Run" in sport and cad_raw < 115:
        cad_raw = round(cad_raw * 2.0, 1)
    pace = _format_pace(dist_m, moving_sec) if ("Run" in sport or sport in ("Walk", "Hike")) else None

    parts = []
    if dist_km:
        parts.append(f"{dist_km:.2f} km")
    if pace:
        parts.append(f"Pace {pace}")
    if cad_raw:
        parts.append(f"Kadens {round(cad_raw)} lpm")
    if avg_hr:
        parts.append(f"HR {round(avg_hr)} bpm")
    elev = float(act.get("total_elevation_gain") or 0.0)
    if elev >= 10:
        parts.append(f"Elev +{round(elev)} m")

    intensity = "Berat" if (avg_hr and avg_hr >= 158) or met >= 9.0 else ("Ringan" if met <= 4.5 else "Sedang")
    return {
        "logged_date": logged_date,
        "source": "strava",
        "external_id": str(act["id"]),
        "activity_type": title,
        "duration_min": dur_min,
        "intensity_label": intensity,
        "distance_km": dist_km,
        "active_kcal": kcal,
        "avg_pace": pace,
        "avg_hr": None if avg_hr is None else round(avg_hr, 1),
        "cadence_avg": cad_raw,
        "notes": " · ".join(parts)[:500],
    }


def _upsert_strava_activities(c, user_id: str, raw_activities: list[dict]) -> tuple[int, int]:
    weight_kg = _user_weight_kg(c, user_id)
    synced = 0
    updated = 0
    for raw in raw_activities:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        mapped = _map_strava_activity(raw, weight_kg)
        dup = c.one(
            "SELECT id FROM activity_logs WHERE user_id=? AND source='strava' AND external_id=?",
            (user_id, mapped["external_id"]),
        )
        if dup:
            c.run(
                """UPDATE activity_logs SET
                       logged_date=?, activity_type=?, duration_min=?, intensity_label=?,
                       distance_km=?, active_kcal=?, avg_pace=?, avg_hr=?, cadence_avg=?, notes=?
                   WHERE id=?""",
                (
                    mapped["logged_date"], mapped["activity_type"], mapped["duration_min"],
                    mapped["intensity_label"], mapped["distance_km"], mapped["active_kcal"],
                    mapped["avg_pace"], mapped["avg_hr"], mapped["cadence_avg"], mapped["notes"],
                    dup["id"],
                ),
            )
            updated += 1
        else:
            c.run(
                """INSERT INTO activity_logs(
                       id, user_id, logged_date, source, external_id, activity_type, duration_min,
                       intensity_label, distance_km, active_kcal, avg_pace, avg_hr, cadence_avg,
                       added_weight_kg, notes, exercises_json
                   ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,0,?,'[]')""",
                (
                    uid(), user_id, mapped["logged_date"], "strava", mapped["external_id"],
                    mapped["activity_type"], mapped["duration_min"], mapped["intensity_label"],
                    mapped["distance_km"], mapped["active_kcal"], mapped["avg_pace"],
                    mapped["avg_hr"], mapped["cadence_avg"], mapped["notes"],
                ),
            )
            synced += 1
    return synced, updated


async def _ensure_fresh_strava_token(user_id: str) -> str:
    cid, csec = _strava_creds()
    if not cid or not csec:
        raise HTTPException(503, "Integrasi Strava belum dikonfigurasi di server (STRAVA_CLIENT_ID / STRAVA_CLIENT_SECRET).")
    with db() as c:
        conn = c.one(
            "SELECT * FROM wearable_connections WHERE user_id=? AND provider='strava'",
            (user_id,),
        )
    if not conn:
        raise HTTPException(404, "Akun Strava belum terhubung.")
    now = int(time.time())
    if int(conn.get("expires_at") or 0) > now + 120:
        return str(conn["access_token"])

    async with httpx.AsyncClient(timeout=httpx.Timeout(15, connect=5)) as client:
        res = await client.post(
            STRAVA_TOKEN_URL,
            data={
                "client_id": cid,
                "client_secret": csec,
                "grant_type": "refresh_token",
                "refresh_token": conn["refresh_token"],
            },
        )
        if not res.is_success:
            logger.warning("Strava token refresh failed (%s): %s", res.status_code, res.text[:200])
            raise HTTPException(502, "Token Strava kedaluwarsa. Hubungkan ulang akun Strava kamu.")
        tok = res.json()
    with db(True) as c:
        c.run(
            """UPDATE wearable_connections
               SET access_token=?, refresh_token=?, expires_at=?, updated_at=CURRENT_TIMESTAMP
               WHERE user_id=? AND provider='strava'""",
            (tok["access_token"], tok.get("refresh_token") or conn["refresh_token"], int(tok.get("expires_at") or now + 21600), user_id),
        )
    return str(tok["access_token"])


async def _sync_strava_for_user(user_id: str, days: int = 14) -> tuple[int, int]:
    token = await _ensure_fresh_strava_token(user_id)
    after_ts = int((datetime.now(timezone.utc) - timedelta(days=max(1, min(90, days)))).timestamp())
    async with httpx.AsyncClient(timeout=httpx.Timeout(20, connect=5)) as client:
        res = await client.get(
            f"{STRAVA_API_BASE}/athlete/activities",
            headers={"Authorization": f"Bearer {token}"},
            params={"after": after_ts, "per_page": 50},
        )
        if res.status_code == 401:
            raise HTTPException(502, "Akses Strava ditolak. Silakan hubungkan ulang akun Strava.")
        if not res.is_success:
            raise HTTPException(502, f"Gagal mengambil aktivitas dari Strava (HTTP {res.status_code}).")
        acts = res.json()
    if not isinstance(acts, list):
        acts = []
    with db(True) as c:
        synced, updated = _upsert_strava_activities(c, user_id, acts)
        c.run(
            "UPDATE wearable_connections SET last_sync_at=CURRENT_TIMESTAMP, updated_at=CURRENT_TIMESTAMP WHERE user_id=? AND provider='strava'",
            (user_id,),
        )
    return synced, updated


@router.get("/integrations/status")
def integrations_status(user=Depends(auth.current)):
    cid, csec = _strava_creds()
    whoop_cfg = bool((os.getenv("WHOOP_CLIENT_ID") or "").strip() and (os.getenv("WHOOP_CLIENT_SECRET") or "").strip())
    with db() as c:
        rows = c.all(
            "SELECT provider, external_user_id, display_label, last_sync_at FROM wearable_connections WHERE user_id=?",
            (user,),
        )
    by_prov = {r["provider"]: r for r in rows}
    st = by_prov.get("strava")
    wh = by_prov.get("whoop")
    return {
        "strava": {
            "configured": bool(cid and csec),
            "connected": bool(st),
            "athlete_name": st["display_label"] if st else "",
            "last_sync_at": st["last_sync_at"] if st else None,
        },
        "whoop": {
            "configured": whoop_cfg,
            "connected": bool(wh),
            "display_label": wh["display_label"] if wh else "",
            "last_sync_at": wh["last_sync_at"] if wh else None,
        },
    }


@router.get("/integrations/strava/connect")
def strava_connect(request: Request, user=Depends(auth.current)):
    cid, csec = _strava_creds()
    if not cid or not csec:
        raise HTTPException(
            503,
            "Strava OAuth belum diaktifkan. Tambahkan STRAVA_CLIENT_ID dan STRAVA_CLIENT_SECRET di Vercel Environment Variables.",
        )
    state = _sign_state(user)
    redir = _redirect_uri(request)
    params = httpx.QueryParams(
        {
            "client_id": cid,
            "redirect_uri": redir,
            "response_type": "code",
            "approval_prompt": "auto",
            "scope": "read,activity:read_all",
            "state": state,
        }
    )
    return {"auth_url": f"{STRAVA_AUTH_URL}?{params}", "redirect_uri": redir}


@router.get("/integrations/strava/callback")
async def strava_callback(
    code: str | None = Query(None),
    state: str | None = Query(None),
    error: str | None = Query(None),
):
    if error or not code or not state:
        return RedirectResponse("/#olahraga?strava=cancelled", status_code=302)
    user_id = _verify_state(state)
    cid, csec = _strava_creds()
    if not cid or not csec:
        return RedirectResponse("/#olahraga?strava=unconfigured", status_code=302)

    async with httpx.AsyncClient(timeout=httpx.Timeout(15, connect=5)) as client:
        res = await client.post(
            STRAVA_TOKEN_URL,
            data={
                "client_id": cid,
                "client_secret": csec,
                "code": code,
                "grant_type": "authorization_code",
            },
        )
        if not res.is_success:
            logger.warning("Strava OAuth exchange failed (%s): %s", res.status_code, res.text[:200])
            return RedirectResponse("/#olahraga?strava=error", status_code=302)
        tok = res.json()

    athlete = tok.get("athlete") or {}
    ext_uid = str(athlete.get("id") or "")
    name = " ".join(x for x in (athlete.get("firstname"), athlete.get("lastname")) if x).strip() or athlete.get("username") or "Atlet Strava"
    with db(True) as c:
        c.run(
            """INSERT INTO wearable_connections(
                   user_id, provider, external_user_id, display_label, access_token, refresh_token, expires_at, scope
               ) VALUES(?,?,?,?,?,?,?,?)
               ON CONFLICT(user_id, provider) DO UPDATE SET
                   external_user_id=excluded.external_user_id,
                   display_label=excluded.display_label,
                   access_token=excluded.access_token,
                   refresh_token=excluded.refresh_token,
                   expires_at=excluded.expires_at,
                   scope=excluded.scope,
                   updated_at=CURRENT_TIMESTAMP""",
            (
                user_id,
                "strava",
                ext_uid,
                name[:80],
                tok["access_token"],
                tok.get("refresh_token") or "",
                int(tok.get("expires_at") or int(time.time()) + 21600),
                "read,activity:read_all",
            ),
        )
    try:
        await _sync_strava_for_user(user_id, days=14)
    except Exception as exc:
        logger.warning("Initial Strava sync skipped: %s", exc)
    return RedirectResponse("/#olahraga?strava=connected", status_code=302)


@router.post("/integrations/strava/sync")
async def strava_sync(
    days: int = Query(14, ge=1, le=90),
    day: str | None = Query(None, alias="date"),
    user=Depends(auth.current),
):
    synced, updated = await _sync_strava_for_user(user, days=days)
    d_str = day or str(today())
    with db() as c:
        summary = get_day_activity_summary(c, user, d_str)
    return {"ok": True, "synced": synced, "updated": updated, **summary}


@router.delete("/integrations/strava")
async def strava_disconnect(user=Depends(auth.current)):
    with db(True) as c:
        conn = c.one("SELECT access_token FROM wearable_connections WHERE user_id=? AND provider='strava'", (user,))
        c.run("DELETE FROM wearable_connections WHERE user_id=? AND provider='strava'", (user,))
    if conn and conn.get("access_token"):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(6, connect=3)) as client:
                await client.post("https://www.strava.com/oauth/deauthorize", data={"access_token": conn["access_token"]})
        except Exception:
            pass
    return {"ok": True}


@router.get("/integrations/strava/webhook")
def strava_webhook_verify(
    mode: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
):
    expected = (os.getenv("STRAVA_WEBHOOK_VERIFY_TOKEN") or "").strip()
    if mode == "subscribe" and expected and hmac.compare_digest(token, expected):
        return {"hub.challenge": challenge}
    raise HTTPException(403, "Invalid webhook verify token")


@router.post("/integrations/strava/webhook")
async def strava_webhook_event(request: Request):
    """Receive real-time activity create/update events pushed from Strava."""
    try:
        ev = await request.json()
    except ValueError:
        return {"ok": True}
    if ev.get("object_type") != "activity" or ev.get("aspect_type") not in ("create", "update"):
        return {"ok": True}
    owner_id = str(ev.get("owner_id") or "")
    act_id = ev.get("object_id")
    if not owner_id or not act_id:
        return {"ok": True}
    with db() as c:
        conn = c.one(
            "SELECT user_id FROM wearable_connections WHERE provider='strava' AND external_user_id=?",
            (owner_id,),
        )
    if not conn:
        return {"ok": True}
    try:
        token = await _ensure_fresh_strava_token(conn["user_id"])
        async with httpx.AsyncClient(timeout=httpx.Timeout(12, connect=4)) as client:
            res = await client.get(f"{STRAVA_API_BASE}/activities/{act_id}", headers={"Authorization": f"Bearer {token}"})
            if res.is_success:
                with db(True) as c:
                    _upsert_strava_activities(c, conn["user_id"], [res.json()])
                    c.run(
                        "UPDATE wearable_connections SET last_sync_at=CURRENT_TIMESTAMP WHERE user_id=? AND provider='strava'",
                        (conn["user_id"],),
                    )
    except Exception as exc:
        logger.warning("Strava webhook ingest error: %s", exc)
    return {"ok": True}
