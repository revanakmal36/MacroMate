"""Offline USDA FoodData Central SR Legacy, April 2018; amounts per 100 g."""
import csv
import re
from functools import lru_cache
from .db import ROOT


def normalize(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


@lru_cache(maxsize=1)
def index():
    records, exact = {}, {}
    with (ROOT / "db/usda_reference.csv").open(encoding="utf-8", newline="") as stream:
        for source in csv.DictReader(stream):
            fid, name = source.pop("id"), source.pop("name")
            row = dict(id=fid, name=name, source="usda", source_ref=fid,
                       **{k:float(v) if v else None for k,v in source.items()})
            records[fid] = row
            exact.setdefault(normalize(name), []).append(fid)
    return records, exact


def exact_id(query):
    normalized = normalize(query)
    ids = index()[1].get(normalized, [])
    if not ids:
        ids = unordered_names().get(tuple(sorted(normalized.split())), [])

    return ids[0] if len(ids)==1 else None


@lru_cache(maxsize=1)
def unordered_names():
    variants = {}
    for label, ids in index()[1].items():
        variants.setdefault(tuple(sorted(label.split())), []).extend(ids)
    return variants


def search(query):
    words = set(normalize(query).split())
    if not words:
        return []
    records, exact = index()
    matches = [(len(key.split()), key, fid) for key, ids in exact.items()
               if words.issubset(key.split()) for fid in ids]
    return [records[fid] for _, _, fid in sorted(matches)[:25]]


def add(c, fid):
    row = index()[0].get(fid)
    if row is None:
        return None
    c.run("""INSERT INTO foods(id,name,source,source_ref,calories,carbs_g,protein_g,fat_g,fiber_g)
             VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
          tuple(row[k] for k in ('id','name','source','source_ref','calories','carbs_g','protein_g','fat_g','fiber_g')))
    return c.one("SELECT * FROM foods WHERE id=? AND source='usda' AND created_by_user_id IS NULL",(fid,))
