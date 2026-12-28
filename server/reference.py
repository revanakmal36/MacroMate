"""Offline USDA FoodData Central SR Legacy, April 2018; amounts per 100 g."""
import csv
import re
from functools import lru_cache
from .db import ROOT


def normalize(text):
    return " ".join(re.findall(r"[^\W_]+", (text or "").casefold()))


@lru_cache(maxsize=1)
def index():
    records, exact = {}, {}
    with (ROOT / "db/usda_reference.csv").open(encoding="utf-8", newline="") as stream:
        for source in csv.DictReader(stream):
            fid, name = source.pop("id"), source.pop("name")
            row = dict(id=fid, name=name, source="usda", source_ref=fid,
                       **{k: float(v) if v else None for k, v in source.items()})
            records[fid] = row
            exact.setdefault(normalize(name), []).append(fid)
    return records, exact


def exact_id(query):
    normalized = normalize(query)
    ids = index()[1].get(normalized, [])
    if not ids:
        ids = unordered_names().get(tuple(sorted(normalized.split())), [])
    return ids[0] if len(ids) == 1 else None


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


_NOISE = {"with", "without", "and", "or", "in", "of", "the", "a", "an", "plain", "fresh", "style", "homemade", "dish", "food"}


def _stem(tok: str) -> str:
    if len(tok) >= 5 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) >= 5 and tok.endswith("es") and tok[-3] in "sxzo":
        return tok[:-2]
    if len(tok) >= 4 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def best_match(query: str) -> dict | None:
    """Find the closest authoritative USDA SR Legacy match for a scanned food description."""
    norm = normalize(query)
    if not norm:
        return None
    eid = exact_id(norm)
    if eid:
        return index()[0][eid]

    tokens = {_stem(t) for t in norm.split() if len(t) >= 2 and t not in _NOISE}
    if not tokens:
        return None
    records, exact = index()
    best = None
    best_score = 0.0
    for key, ids in exact.items():
        k_tokens = {_stem(t) for t in key.split() if len(t) >= 2 and t not in _NOISE}
        if not k_tokens:
            continue
        inter = tokens & k_tokens
        if not inter:
            continue
        # Require high recall of query tokens so we never mismatch unrelated foods
        recall = len(inter) / len(tokens)
        jaccard = len(inter) / len(tokens | k_tokens)
        if recall < 0.75:
            continue
        score = recall * 0.65 + jaccard * 0.35
        if len(tokens) == 1 and len(k_tokens) > 3:
            score -= 0.15
        if score > best_score and score >= 0.62:
            best_score = score
            best = records[ids[0]]
    return best


def add(c, fid):
    row = index()[0].get(fid)
    if row is None:
        return None
    c.run(
        """INSERT INTO foods(id,name,source,source_ref,calories,carbs_g,protein_g,fat_g,fiber_g)
           VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
        tuple(row[k] for k in ("id", "name", "source", "source_ref", "calories", "carbs_g", "protein_g", "fat_g", "fiber_g")),
    )
    return c.one("SELECT * FROM foods WHERE id=? AND source='usda' AND created_by_user_id IS NULL", (fid,))
