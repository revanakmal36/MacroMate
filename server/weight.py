from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from . import auth
from .db import db
from .nutrition import today

router = APIRouter()

class WeightEntry(BaseModel):
    day: date
    kg: float = Field(gt=0, le=500)
    target: float = Field(gt=0, le=500)

@router.get("/weight")
def history(user=Depends(auth.current)):
    with db() as c:
        rows = c.all("SELECT day,kg FROM weight_entries WHERE user_id=? ORDER BY day", (user,))
        goal = c.one("SELECT target FROM weight_goals WHERE user_id=?", (user,))
    return {"rows": rows, "target": goal["target"] if goal else None}

@router.put("/weight")
def record(body: WeightEntry, user=Depends(auth.current)):
    if body.day > today():
        raise HTTPException(422, "Tanggal di masa depan.")
    with db(True) as c:
        c.lock_user(user)
        c.run("""INSERT INTO weight_entries(user_id,day,kg) VALUES(?,?,?)
                 ON CONFLICT(user_id,day) DO UPDATE SET kg=excluded.kg""",
              (user,str(body.day),body.kg))
        c.run("""INSERT INTO weight_goals(user_id,target) VALUES(?,?)
                 ON CONFLICT(user_id) DO UPDATE SET target=excluded.target""",(user,body.target))
    return {"ok":True}
