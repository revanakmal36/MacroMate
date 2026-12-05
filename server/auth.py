import hashlib
import hmac
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
import jwt
from .db import DATA, db, uid
from .models import ChangePassword, Login, Refresh, Register, validate_strong_password
from .nutrition import age_of, today

router = APIRouter(prefix="/auth")
scheme = HTTPBearer(auto_error=False)

MAX_LOGIN_ATTEMPTS = int(os.getenv("MAX_LOGIN_ATTEMPTS", "5"))
LOCKOUT_MINUTES = int(os.getenv("LOGIN_LOCKOUT_MINUTES", "15"))


def _hash_password(raw: str) -> str:
    return Argon2id(
        salt=os.urandom(16), length=32, iterations=3, lanes=1, memory_cost=65536
    ).derive_phc_encoded(raw.encode())


def _verify_password(raw: str, phc_hash: str) -> bool:
    try:
        Argon2id.verify_phc_encoded(raw.encode(), phc_hash)
        return True
    except InvalidKey:
        return False


# Precomputed dummy hash to equalize response time on unknown emails (anti-enumeration).
_DUMMY_HASH = _hash_password("Dummy!Pass0wordForTimingSafety")


def _hash_refresh_id(refresh_id: str) -> str:
    return hashlib.sha256(refresh_id.encode("utf-8")).hexdigest()


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def get_secret():
    if secret := os.getenv("JWT_SECRET"):
        if len(secret) < 32:
            raise RuntimeError("JWT_SECRET minimal 32 karakter")
        return secret
    path = DATA / "jwt.key"
    if not path.exists():
        temp = DATA / (uid() + ".tmp")
        with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(secrets.token_hex(48))
        try:
            os.link(temp, path)
        except FileExistsError:
            pass
        finally:
            temp.unlink()
    return path.read_text().strip()


SECRET = get_secret()


def encode(user, sid, kind, lifetime, token_id):
    now = int(time.time())
    return jwt.encode(
        dict(sub=user, sid=sid, typ=kind, iat=now, exp=now + lifetime, jti=token_id, iss="rasa-api"),
        SECRET,
        algorithm="HS256",
    )


def decode(token, kind):
    try:
        data = jwt.decode(
            token,
            SECRET,
            algorithms=["HS256"],
            issuer="rasa-api",
            options={"require": ["exp", "sub", "sid", "typ", "jti"]},
        )
        if data["typ"] == kind:
            return data
    except jwt.PyJWTError:
        pass
    raise HTTPException(401, "Sesi tidak berlaku. Silakan masuk kembali.")


def tokens(user, sid, refresh_id):
    return dict(
        access_token=encode(user, sid, "access", 1800, uid()),
        refresh_token=encode(user, sid, "refresh", 30 * 86400, refresh_id),
        token_type="bearer",
    )


def new_session(c, user):
    sid, refresh_id = uid(), uid()
    c.run("INSERT INTO sessions(id,user_id,refresh_id) VALUES(?,?,?)", (sid, user, _hash_refresh_id(refresh_id)))
    return tokens(user, sid, refresh_id)


def claims(cred: HTTPAuthorizationCredentials | None = Depends(scheme)):
    data = decode(cred.credentials if cred else "", "access")
    with db() as c:
        if not c.one("SELECT id FROM sessions WHERE id=? AND user_id=?", (data["sid"], data["sub"])):
            raise HTTPException(401, "Sesi telah berakhir.")
    return data


def current(data=Depends(claims)):
    return data["sub"]


def optional_current(cred: HTTPAuthorizationCredentials | None = Depends(scheme)) -> str | None:
    if not cred or not cred.credentials:
        return None
    try:
        data = decode(cred.credentials, "access")
    except HTTPException:
        return None
    with db() as c:
        if not c.one("SELECT id FROM sessions WHERE id=? AND user_id=?", (data["sid"], data["sub"])):
            return None
    return data["sub"]


def _parse_ts(val) -> datetime | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(val))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


@router.post("/register", status_code=201)
def register(body: Register):
    if not 18 <= age_of(body.birth_date, today()) <= 60:
        raise HTTPException(422, "Aplikasi ini menghitung target untuk dewasa sehat usia 18–60 tahun.")
    password = _hash_password(body.password)
    user = uid()
    with db(True) as c:
        result = c.run(
            """INSERT INTO users(id,email,password_hash,gender,birth_date,disclaimer_accepted_at)
               VALUES(?,?,?,?,?,?) ON CONFLICT(email) DO NOTHING""",
            (user, body.email, password, body.gender, str(body.birth_date), datetime.now(timezone.utc).isoformat()),
        )
        if not result.rowcount:
            raise HTTPException(409, "Email sudah terdaftar.")
        return new_session(c, user)


@router.post("/login")
def login(body: Login, request: Request):
    ip = _client_ip(request)
    now = datetime.now(timezone.utc)
    with db() as c:
        attempt = c.one("SELECT failed_count, locked_until FROM login_attempts WHERE email=? AND ip=?", (body.email, ip))
        if attempt:
            locked_until = _parse_ts(attempt["locked_until"])
            if locked_until and locked_until > now:
                wait_sec = max(1, int((locked_until - now).total_seconds()))
                wait_min = max(1, (wait_sec + 59) // 60)
                raise HTTPException(
                    429,
                    f"Terlalu banyak percobaan masuk gagal. Coba lagi dalam {wait_min} menit.",
                    headers={"Retry-After": str(wait_sec)},
                )
        user = c.one("SELECT id,password_hash FROM users WHERE email=?", (body.email,))

    if user:
        valid = _verify_password(body.password, user["password_hash"])
    else:
        _verify_password(body.password, _DUMMY_HASH)
        valid = False

    if not valid:
        with db(True) as c:
            row = c.one("SELECT failed_count, last_attempt_at FROM login_attempts WHERE email=? AND ip=?", (body.email, ip))
            prev_count = 0
            if row:
                last_at = _parse_ts(row["last_attempt_at"])
                if last_at and (now - last_at) <= timedelta(minutes=LOCKOUT_MINUTES):
                    prev_count = int(row["failed_count"])
            new_count = prev_count + 1
            lock_until = (now + timedelta(minutes=LOCKOUT_MINUTES)).isoformat() if new_count >= MAX_LOGIN_ATTEMPTS else None
            c.run(
                """INSERT INTO login_attempts(email, ip, failed_count, locked_until, last_attempt_at)
                   VALUES(?,?,?,?,?)
                   ON CONFLICT(email, ip) DO UPDATE SET failed_count=excluded.failed_count,
                   locked_until=excluded.locked_until, last_attempt_at=excluded.last_attempt_at""",
                (body.email, ip, new_count, lock_until, now.isoformat()),
            )
        raise HTTPException(401, "Email atau kata sandi salah.")

    with db(True) as c:
        c.run("DELETE FROM login_attempts WHERE email=? AND ip=?", (body.email, ip))
        return new_session(c, user["id"])


@router.post("/refresh")
def refresh(body: Refresh):
    data = decode(body.refresh_token, "refresh")
    new_id = uid()
    new_hash = _hash_refresh_id(new_id)
    presented_hash = _hash_refresh_id(data["jti"])
    with db(True) as c:
        sess = c.one("SELECT refresh_id FROM sessions WHERE id=? AND user_id=?", (data["sid"], data["sub"]))
        if not sess:
            raise HTTPException(401, "Sesi tidak berlaku.")
        stored = sess["refresh_id"]
        # Support both hashed refresh_id (new) and plaintext refresh_id (legacy migration).
        matches = hmac.compare_digest(stored, presented_hash) or hmac.compare_digest(stored, data["jti"])
        if not matches:
            # Refresh token replay detected: revoke all sessions for this account.
            c.run("DELETE FROM sessions WHERE user_id=?", (data["sub"],))
            raise HTTPException(401, "Aktivitas sesi mencurigakan terdeteksi. Silakan masuk ulang.")
        updated = c.run(
            "UPDATE sessions SET refresh_id=? WHERE id=? AND user_id=? AND refresh_id=?",
            (new_hash, data["sid"], data["sub"], stored),
        )
        if not updated.rowcount:
            raise HTTPException(401, "Sesi tidak berlaku.")
        return tokens(data["sub"], data["sid"], new_id)


@router.post("/logout")
def logout(data=Depends(claims)):
    with db(True) as c:
        c.run("DELETE FROM sessions WHERE id=? AND user_id=?", (data["sid"], data["sub"]))
    return {"ok": True}


@router.post("/logout-all")
def logout_all(data=Depends(claims)):
    with db(True) as c:
        c.run("DELETE FROM sessions WHERE user_id=?", (data["sub"],))
    return {"ok": True}


@router.get("/sessions")
def active_sessions(data=Depends(claims)):
    with db() as c:
        row = c.one("SELECT COUNT(*) AS count FROM sessions WHERE user_id=?", (data["sub"],))
    return {"active_sessions": int(row["count"]) if row else 0}


@router.post("/change-password")
def change_password(body: ChangePassword, data=Depends(claims)):
    user_id = data["sub"]
    with db() as c:
        user = c.one("SELECT email, password_hash FROM users WHERE id=?", (user_id,))
    if not user or not _verify_password(body.current_password, user["password_hash"]):
        raise HTTPException(401, "Kata sandi saat ini tidak sesuai.")
    try:
        validate_strong_password(body.new_password, user["email"])
    except ValueError as err:
        raise HTTPException(422, str(err))
    if body.current_password == body.new_password:
        raise HTTPException(422, "Kata sandi baru harus berbeda dari kata sandi saat ini.")
    new_hash = _hash_password(body.new_password)
    with db(True) as c:
        c.run("UPDATE users SET password_hash=? WHERE id=?", (new_hash, user_id))
        # Revoke all other active sessions on password change.
        c.run("DELETE FROM sessions WHERE user_id=? AND id!=?", (user_id, data["sid"]))
    return {"ok": True}
