"""Pembaruan katalog MacroMate. Jalankan ketika server berhenti."""
import csv
import io
import json
import math
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ZIP_NAME = "FoodData_Central_sr_legacy_food_json_2018-04.zip"
URL = "https://fdc.nal.usda.gov/fdc-datasets/" + ZIP_NAME
ROOT = Path(__file__).resolve().parent

# Awalan deskripsi SR Legacy. Keterangan dalam kurung kadang ditambahkan USDA.
NAMES = {
    "beef, ground, 90% lean meat / 10% fat, raw": "Daging sapi giling 10% lemak, mentah",
    "beef, ground, 85% lean meat / 15% fat, raw": "Daging sapi giling 15% lemak, mentah",
    "fish, tilapia, raw": "Ikan nila, mentah",
    "fish, tilapia, cooked, dry heat": "Ikan nila, matang panas kering",
    "fish, salmon, atlantic, farmed, cooked, dry heat": "Ikan salmon Atlantik budidaya, matang panas kering",
    "mollusks, squid, mixed species, raw": "Cumi-cumi, mentah",
    "mollusks, mussel, blue, raw": "Kerang biru, mentah",
    "crustaceans, shrimp, mixed species, raw": "Udang, mentah",
    "crustaceans, shrimp, mixed species, cooked, moist heat": "Udang, matang dengan panas basah",
    "apples, raw, with skin": "Apel dengan kulit, segar",
    "avocados, raw, all commercial varieties": "Alpukat, segar",
    "guavas, common, raw": "Jambu biji, segar",
    "mangos, raw": "Mangga, segar",
    "oranges, raw, all commercial varieties": "Jeruk manis, segar",
    "papayas, raw": "Pepaya, segar",
    "pineapple, raw, all varieties": "Nanas, segar",
    "strawberries, raw": "Stroberi, segar",
    "watermelon, raw": "Semangka, segar",
    "oats": "Oats (oat utuh kering)",
    "yogurt, greek, plain, nonfat": "Greek yoghurt (yogurt Yunani), tawar tanpa lemak",
    "peanut butter, smooth style, without salt": "Peanut butter (selai kacang halus), tanpa garam",
    "peanut butter, smooth style, with salt": "Peanut butter (selai kacang halus), dengan garam",
}
for cut, part in [("breast", "Dada"), ("thigh", "Paha atas"), ("drumstick", "Paha bawah")]:
    for kind, skin in [("meat only", "tanpa kulit"), ("meat and skin", "dengan kulit")]:
        for method, state in [("raw", "mentah"), ("cooked, roasted", "panggang")]:
            for prefix in ("", "dark meat, "):
                NAMES[f"chicken, broilers or fryers, {prefix}{cut}, {kind}, {method}"] = (
                    f"{part} ayam {skin}, {state}"
                )

def update(archive):
    catalog = ROOT / "db" / "foods.csv"
    backend = ROOT / "server" / "main.py"
    code = backend.read_text(encoding="utf-8")
    old = "AND lower(name) LIKE ? ORDER BY name LIMIT 75"
    new = "AND NOT (source='tkpi_kemenkes' AND id IN ('DR007','DR018')) " + old
    if new not in code and code.count(old) != 1:
        raise ValueError("Versi backend tidak cocok. File belum diubah.")

    with catalog.open(encoding="utf-8-sig", newline="") as inp:
        reader = csv.DictReader(inp)
        fields = reader.fieldnames
        rows = {r["id"]: r for r in reader if r["id"] not in {"DR007","DR018"}}
    with zipfile.ZipFile(archive) as z:
        member = next((n for n in z.namelist() if n.lower().endswith(".json")), None)
        if not member:
            raise ValueError("Pilih unduhan SR Legacy dalam format JSON.")
        with z.open(member) as f:
            foods = json.load(f)["SRLegacyFoods"]

    matches = set()
    added = []
    for food in foods:
        desc = " ".join(food["description"].lower().split()).split(" (includes foods")[0]
        name = NAMES.get(desc)
        if name is None or name in matches:
            continue
        fid = str(food["fdcId"])
        values = {}
        for entry in food.get("foodNutrients", []):
            n = entry["nutrient"]
            unit = {"KCAL": {1008}, "G": {1003,1004,1005}}.get(n["unitName"].upper(), set())
            amount = entry.get("amount")
            if n["id"] in unit and isinstance(amount,(int,float)) and math.isfinite(amount) and amount >= 0:
                values[n["id"]] = amount
        if not {1008,1005,1003,1004} <= values.keys():
            continue
        matches.add(name)
        if fid not in rows:
            rows[fid] = dict(id=fid,name=name,source="usda",source_ref=fid,calories=values[1008],
                             carbs_g=values[1005],protein_g=values[1003],fat_g=values[1004])
            added.append(name)
    if not matches:
        raise ValueError("Tidak menemukan makanan yang sesuai. File belum diubah.")

    for path in (catalog, backend):
        backup = path.with_suffix(path.suffix + ".sebelum-update")
        if not backup.exists():
            shutil.copy2(path, backup)
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows.values())
    replacements = [(catalog, buf.getvalue())]
    if new not in code:
        replacements.append((backend, code.replace(old,new,1)))
    for file, content in replacements:
        tmp = file.with_suffix(file.suffix + ".tmp")
        tmp.write_bytes(content.encode("utf-8"))
        tmp.replace(file)
    print(f"Selesai. {len(added)} makanan baru. {len(matches)} jenis cocok dengan USDA.")
    for name in sorted(added):
        print(" +",name)

def main():
    if not (ROOT/"db/foods.csv").is_file() or not (ROOT/"server/main.py").is_file():
        raise ValueError("Letakkan update_katalog.py di sebelah Mulai-MacroMate.cmd.")
    archive = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/ZIP_NAME
    if archive.is_file():
        update(archive)
        return
    print("Mengunduh data USDA SR Legacy...")
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)/ZIP_NAME
        with urllib.request.urlopen(URL, timeout=120) as response, dest.open("wb") as out:
            shutil.copyfileobj(response,out)
        update(dest)

if __name__=="__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        sys.exit(f"Pembaruan terhenti: {error}\nJika unduhan gagal, unduh SR Legacy April 2018 (JSON) dari "
                 "https://fdc.nal.usda.gov/download-datasets/ lalu jalankan skrip dengan path ZIP sebagai argumen.")
