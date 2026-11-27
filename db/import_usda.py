"""Impor satu unduhan JSON SR Legacy USDA ke katalog lokal MacroMate."""
import argparse
import json
from pathlib import Path

from server.db import db, init
from server.models import CatalogDensity
from pydantic import ValidationError

COLUMNS={1008:("calories","KCAL"),1005:("carbs_g","G"),1003:("protein_g","G"),1004:("fat_g","G"),1079:("fiber_g","G")}


def import_file(path):
    with path.open(encoding="utf-8-sig") as f:
        payload=json.load(f)
    if not isinstance(payload,dict) or not isinstance(payload.get("SRLegacyFoods"),list):
        raise ValueError("Pilih JSON SR Legacy dengan daftar SRLegacyFoods.")
    init()
    added=skipped=0
    with db(True) as c:
        for row in payload["SRLegacyFoods"]:
            density={}
            for component in row.get("foodNutrients",[]):
                nutrient=component.get("nutrient",{})
                spec=COLUMNS.get(nutrient.get("id"))
                if spec and str(nutrient.get("unitName")).upper()==spec[1]:
                    density[spec[0]]=component.get("amount")
            try:
                values=CatalogDensity(**density)
                food_id=str(int(row['fdcId']))
                name=row['description'].strip()
                if not name:
                    raise ValueError()
            except (KeyError,TypeError,ValueError,ValidationError):
                skipped+=1
                continue
            result=c.run("""INSERT INTO foods(id,name,source,source_ref,calories,carbs_g,protein_g,fat_g,fiber_g)
                            VALUES(?,?,'usda',?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                         (food_id,name,food_id,values.calories,values.carbs_g,values.protein_g,values.fat_g,values.fiber_g))
            added+=result.rowcount
            if result.rowcount == 0 and values.fiber_g is not None:
                c.run("""UPDATE foods SET fiber_g=? WHERE id=? AND source='usda'
                         AND fiber_g IS NULL""",(values.fiber_g,food_id))
    return added,skipped


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path)
    added,skipped=import_file(parser.parse_args().file)
    print(f"Ditambahkan {added} makanan. Dilewati karena data tidak lengkap/tidak valid: {skipped}.")
