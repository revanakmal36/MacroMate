"""
Impor massal produk kemasan Indonesia (barcode EAN-13 899... & produk populer di Indonesia)
dari Open Food Facts ke database MacroMate (PostgreSQL Railway maupun SQLite lokal).

Pemakaian:
  # Impor langsung ke PostgreSQL Railway (salin DATABASE_URL publik dari Railway -> Postgres -> Variables):
  $env:DATABASE_URL = "postgresql://postgres:PASSWORD@HOST:PORT/railway?sslmode=require"
  python -m db.import_off_indonesia --pages 25
"""
import argparse
import re
import sys
import time
import httpx
from server import barcodes, catalog
from server.db import db, init


def fetch_page(client: httpx.Client, page: int, page_size: int = 100) -> list[dict]:
    url = "https://world.openfoodfacts.org/cgi/search.pl"
    params = {
        "action": "process",
        "tagtype_0": "countries",
        "tag_contains_0": "contains",
        "tag_0": "indonesia",
        "sort_by": "unique_scans_n",
        "page_size": page_size,
        "page": page,
        "fields": "code,product_name,product_name_id,brands,nutriments",
        "json": 1,
    }
    res = client.get(url, params=params, headers={"User-Agent": "MacroMate/3.0 (bulk-indonesia-importer)"})
    res.raise_for_status()
    data = res.json()
    return data.get("products") or []


def run_import(pages: int, page_size: int, delay: float) -> None:
    init()
    inserted = 0
    skipped_invalid = 0
    skipped_dup = 0

    with db() as c:
        existing_codes = {
            r["source_ref"]
            for r in c.all("SELECT source_ref FROM foods WHERE source_ref IS NOT NULL AND source='openfoodfacts'")
        }
        existing_names = {
            catalog.normalize_food_name(r["name"])
            for r in c.all("SELECT name FROM foods WHERE source != 'ai_estimate'")
        }

    print(f"Memulai impor hingga {pages * page_size} produk kemasan terpopuler Indonesia dari Open Food Facts...")
    with httpx.Client(timeout=httpx.Timeout(25, connect=8)) as client:
        for page in range(1, pages + 1):
            try:
                products = fetch_page(client, page, page_size)
            except (httpx.HTTPError, ValueError) as exc:
                print(f"[Halaman {page}/{pages}] Gagal mengambil data ({exc}), lanjut halaman berikutnya...")
                time.sleep(delay * 2)
                continue

            if not products:
                print(f"[Halaman {page}/{pages}] Tidak ada produk lagi. Selesai lebih awal.")
                break

            batch_added = 0
            with db(True) as c:
                for prod in products:
                    code = re.sub(r"\D", "", str(prod.get("code") or ""))
                    if not 8 <= len(code) <= 14:
                        skipped_invalid += 1
                        continue
                    if code in existing_codes:
                        skipped_dup += 1
                        continue
                    parsed = barcodes._parse_off_product(prod, code)
                    if not parsed:
                        skipped_invalid += 1
                        continue
                    norm_name = catalog.normalize_food_name(parsed["name"])
                    if not norm_name or norm_name in existing_names:
                        skipped_dup += 1
                        continue
                    try:
                        catalog.validate_nutrition_plausibility(
                            parsed["calories"], parsed["carbs_g"], parsed["protein_g"], parsed["fat_g"], parsed["fiber_g"]
                        )
                    except ValueError:
                        skipped_invalid += 1
                        continue

                    fid = f"OFF-{code}"
                    res = c.run(
                        """INSERT INTO foods(id,name,source,source_ref,created_by_user_id,calories,carbs_g,protein_g,fat_g,fiber_g)
                           VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                        (
                            fid,
                            parsed["name"],
                            "openfoodfacts",
                            code,
                            None,
                            parsed["calories"],
                            parsed["carbs_g"],
                            parsed["protein_g"],
                            parsed["fat_g"],
                            parsed["fiber_g"],
                        ),
                    )
                    if res.rowcount:
                        existing_codes.add(code)
                        existing_names.add(norm_name)
                        inserted += 1
                        batch_added += 1

            print(f"[Halaman {page}/{pages}] +{batch_added} produk valid ditambahkan (Total baru: {inserted})")
            if page < pages:
                time.sleep(delay)

    with db(True) as c:
        dedup = catalog.deduplicate_foods(c)
        total_now = c.one("SELECT COUNT(*) AS n FROM foods WHERE created_by_user_id IS NULL")["n"]

    print("\n=== Selesai Impor Barcode Indonesia ===")
    print(f"Produk baru ditambahkan : {inserted}")
    print(f"Dilewati (duplikat)     : {skipped_dup}")
    print(f"Dilewati (data kurang)  : {skipped_invalid}")
    print(f"Duplikat dibersihkan    : {dedup['removed_duplicates']}")
    print(f"Total katalog global    : {total_now} item")


def main():
    parser = argparse.ArgumentParser(description="Impor massal barcode makanan/minuman Indonesia dari Open Food Facts.")
    parser.add_argument("--pages", type=int, default=25, help="Jumlah halaman (100 produk/halaman, default 25 = 2500 produk)")
    parser.add_argument("--page-size", type=int, default=100, help="Jumlah produk per halaman (maks 100)")
    parser.add_argument("--delay", type=float, default=0.8, help="Jeda antar halaman dalam detik")
    args = parser.parse_args()
    run_import(max(1, args.pages), min(100, max(10, args.page_size)), max(0.3, args.delay))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nImpor dihentikan oleh pengguna. Data yang sudah masuk tetap tersimpan aman.")
        sys.exit(0)
