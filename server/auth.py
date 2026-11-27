import os
import secrets
import time
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
import jwt
from .db import DATA, db, uid
from .models import Login, Register, Refresh
from .nutrition import age_of, today

router = APIRouter(prefix="/auth")
scheme = HTTPBearer(auto_error=False)


def get_secret():
    if secret := os.getenv("JWT_SECRET"):
        if len(secret) < 32:
            raise RuntimeError("JWT_SECRET minimal 32 karakter")
        return secret
    path = DATA / "jwt.key"
    if not path.exists():
        temp = DATA / (uid()+".tmp")
        with os.fdopen(os.open(temp, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600),"w") as f:
            f.write(secrets.token_hex(48))
        try:
            os.link(temp, path)
        except FileExistsError:
            pass
        finally:
            temp.unlink()
    return path.read_text()


SECRET = get_secret()


def encode(user, sid, kind, lifetime, token_id):
    now = int(time.time())
    return jwt.encode(dict(sub=user, sid=sid, typ=kind, iat=now, exp=now+lifetime, jti=token_id,
                           iss="rasa-api"), SECRET, algorithm="HS256")


def decode(token, kind):
    try:
        data = jwt.decode(token, SECRET, algorithms=["HS256"], issuer="rasa-api",
                          options={"require":["exp","sub","sid","typ","jti"]})
        if data["typ"] == kind:
            return data
    except jwt.PyJWTError:
        pass
    raise HTTPException(401, "Sesi tidak berlaku. Silakan masuk kembali.")


def tokens(user, sid, refresh_id):
    return dict(access_token=encode(user,sid,"access",1800,uid()),
                refresh_token=encode(user,sid,"refresh",30*86400,refresh_id), token_type="bearer")


def new_session(c, user):
    sid, refresh_id = uid(), uid()
    c.run("INSERT INTO sessions VALUES(?,?,?)",(sid,user,refresh_id))
    return tokens(user,sid,refresh_id)


def claims(cred: HTTPAuthorizationCredentials | None = Depends(scheme)):
    data = decode(cred.credentials if cred else "", "access")
    with db() as c:
        if not c.one("SELECT id FROM sessions WHERE id=? AND user_id=?", (data["sid"],data["sub"])):
            raise HTTPException(401, "Sesi telah berakhir.")
    return data


def current(data=Depends(claims)):
    return data["sub"]


@router.post("/register", status_code=201)
def register(body: Register):
    if not 18 <= age_of(body.birth_date,today()) <= 60:
        raise HTTPException(422,"Aplikasi ini menghitung target untuk dewasa sehat usia 18–60 tahun.")
    password = Argon2id(salt=os.urandom(16),length=32,iterations=3,lanes=1,memory_cost=65536
                         ).derive_phc_encoded(body.password.encode())
    user = uid()
    with db(True) as c:
        result=c.run("""INSERT INTO users(id,email,password_hash,gender,birth_date,disclaimer_accepted_at)
                        VALUES(?,?,?,?,?,?) ON CONFLICT(email) DO NOTHING""",
                     (user,body.email,password,body.gender,str(body.birth_date),datetime.now(timezone.utc).isoformat()))
        if not result.rowcount:
            raise HTTPException(409,"Email sudah terdaftar.")
        return new_session(c,user)


@router.post("/login")
def login(body: Login):
    with db() as c:
        user=c.one("SELECT id,password_hash FROM users WHERE email=?",(body.email,))
    if user:
        try:
            Argon2id.verify_phc_encoded(body.password.encode(),user["password_hash"])
        except InvalidKey:
            user=None
    if not user:
        raise HTTPException(401,"Email atau kata sandi salah.")
    with db(True) as c:
        return new_session(c,user["id"])


@router.post("/refresh")
def refresh(body: Refresh):
    data=decode(body.refresh_token,"refresh")
    new_id=uid()
    with db(True) as c:
        updated=c.run("UPDATE sessions SET refresh_id=? WHERE id=? AND user_id=? AND refresh_id=?",
                      (new_id,data["sid"],data["sub"],data["jti"]))
        if not updated.rowcount:
            raise HTTPException(401,"Sesi tidak berlaku.")
        return tokens(data["sub"],data["sid"],new_id)


@router.post("/logout")
def logout(data=Depends(claims)):
    with db(True) as c:
        c.run("DELETE FROM sessions WHERE id=? AND user_id=?",(data["sid"],data["sub"]))
    return {"ok":True}
