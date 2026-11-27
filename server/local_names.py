"""Match a photographed local food to a seeded reference, preserving specific variants."""
import csv
from functools import lru_cache
from .db import ROOT
from .reference import normalize

SPELLING = {"mie":"mi", "mee":"mi", "krupuk":"kerupuk", "yogurt":"yoghurt"}
VISUAL = {"tipis", "berpori", "terlihat"}
ALIASES = {"mi goreng":"MY221010", "fried noodles":"MY221010",
           "kerupuk":"EST-BP044", "kerupuk goreng":"EST-BP044",
           "kerupuk udang":"BP045", "kerupuk kemplang":"BP042",
           "kerupuk mi kuning":"BP044"}


def key(text):
    words = (SPELLING.get(w,w) for w in normalize(text).split() if w not in VISUAL)
    return tuple(sorted(set(words)))


@lru_cache(maxsize=1)
def lookup():
    matches = {}
    with (ROOT / "db/foods.csv").open(encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            matches.setdefault(key(row["name"]),set()).add(row["id"])
    for label, fid in ALIASES.items():
        matches.setdefault(key(label),set()).add(fid)
    return {label:next(iter(ids)) for label,ids in matches.items() if len(ids)==1}


def resolve(c,name,method):
    for text in (name+" "+method,name):
        fid=lookup().get(key(text))
        if fid:
            return c.one("SELECT * FROM foods WHERE id=? AND created_by_user_id IS NULL",(fid,))
    return None
