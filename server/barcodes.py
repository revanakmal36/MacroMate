"""Built-in Indonesian packaged food/drink barcode catalog & multi-source Open Food Facts lookup."""
import re
import httpx

# Curated popular Indonesian packaged foods & beverages (nutrition per 100 g or 100 ml).
# Automatically checked first before querying external APIs.
LOCAL_BARCODES: dict[str, dict] = {
    "8998009010101": {"name": "Ultra Milk Full Cream", "calories": 60, "carbs_g": 4.8, "protein_g": 3.2, "fat_g": 3.2, "fiber_g": 0.0},
    "8998009010125": {"name": "Ultra Milk Cokelat", "calories": 76, "carbs_g": 11.2, "protein_g": 3.2, "fat_g": 2.4, "fiber_g": 0.4},
    "8998009010200": {"name": "Ultra Milk Low Fat High Calcium", "calories": 44, "carbs_g": 5.2, "protein_g": 3.2, "fat_g": 1.2, "fiber_g": 0.0},
    "8992696404441": {"name": "Bear Brand Susu Steril", "calories": 63, "carbs_g": 4.7, "protein_g": 3.2, "fat_g": 3.7, "fiber_g": 0.0},
    "8991906101019": {"name": "Yakult Minuman Susu Fermentasi", "calories": 77, "carbs_g": 18.5, "protein_g": 1.5, "fat_g": 0.0, "fiber_g": 0.0},
    "8996006856026": {"name": "Teh Botol Sosro Original", "calories": 36, "carbs_g": 9.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8996001600269": {"name": "Teh Pucuk Harum Melati", "calories": 32, "carbs_g": 8.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8997035600017": {"name": "Pocari Sweat Minuman Isotonik", "calories": 28, "carbs_g": 6.8, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8992761136024": {"name": "Hydro Coco Air Kelapa Asli", "calories": 24, "carbs_g": 6.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8992696411227": {"name": "Milo Active-Go UHT", "calories": 78, "carbs_g": 12.2, "protein_g": 2.8, "fat_g": 2.2, "fiber_g": 0.5},
    "8991002101234": {"name": "Good Day Cappuccino", "calories": 72, "carbs_g": 13.5, "protein_g": 1.2, "fat_g": 1.6, "fiber_g": 0.0},
    "8993560021116": {"name": "Cimory Yogurt Drink Original", "calories": 76, "carbs_g": 13.6, "protein_g": 2.4, "fat_g": 1.2, "fiber_g": 0.4},
    "8993560021123": {"name": "Cimory Yogurt Drink Strawberry", "calories": 76, "carbs_g": 14.0, "protein_g": 2.4, "fat_g": 1.2, "fiber_g": 0.4},
    "8997236480012": {"name": "Oatside Barista Blend Oat Milk", "calories": 62, "carbs_g": 7.5, "protein_g": 1.0, "fat_g": 3.0, "fiber_g": 0.8},
    "089686043204": {"name": "Indomie Mi Goreng Original (kering)", "calories": 470, "carbs_g": 63.5, "protein_g": 9.4, "fat_g": 19.8, "fiber_g": 2.4},
    "89686043204": {"name": "Indomie Mi Goreng Original (kering)", "calories": 470, "carbs_g": 63.5, "protein_g": 9.4, "fat_g": 19.8, "fiber_g": 2.4},
    "8998866200578": {"name": "Indomie Mi Goreng Original (kering)", "calories": 470, "carbs_g": 63.5, "protein_g": 9.4, "fat_g": 19.8, "fiber_g": 2.4},
    "8998866200301": {"name": "Indomie Rasa Soto Mie (kering)", "calories": 443, "carbs_g": 64.3, "protein_g": 10.0, "fat_g": 15.7, "fiber_g": 2.8},
    "8998866200318": {"name": "Indomie Rasa Ayam Bawang (kering)", "calories": 449, "carbs_g": 63.8, "protein_g": 10.1, "fat_g": 17.4, "fiber_g": 2.9},
    "8992802612018": {"name": "Fitbar Chocolate Multigrain", "calories": 409, "carbs_g": 68.2, "protein_g": 9.1, "fat_g": 13.6, "fiber_g": 4.5},
    "8997035601014": {"name": "Soyjoy Strawberry Soy Bar", "calories": 467, "carbs_g": 43.3, "protein_g": 16.7, "fat_g": 26.7, "fiber_g": 10.0},
    "8991001100016": {"name": "SilverQueen Cashew Milk Chocolate", "calories": 554, "carbs_g": 52.3, "protein_g": 9.2, "fat_g": 33.8, "fiber_g": 3.1},
    "8996001301128": {"name": "Beng-Beng Wafer Caramel", "calories": 480, "carbs_g": 64.0, "protein_g": 4.0, "fat_g": 24.0, "fiber_g": 4.0},
    "8993560028016": {"name": "Kanzler Singles Sosis Original", "calories": 246, "carbs_g": 7.7, "protein_g": 12.3, "fat_g": 18.5, "fiber_g": 0.0},
    "8992702000018": {"name": "Sari Roti Tawar Kupas", "calories": 270, "carbs_g": 51.0, "protein_g": 8.5, "fat_g": 3.5, "fiber_g": 2.5},
    "8851028003018": {"name": "V-Soy Multi-Grain Soy Milk", "calories": 65, "carbs_g": 7.5, "protein_g": 3.5, "fat_g": 2.5, "fiber_g": 1.0},
    "8996001600146": {"name": "Le Minerale Air Mineral", "calories": 0, "carbs_g": 0.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8886008101053": {"name": "Aqua Air Mineral", "calories": 0, "carbs_g": 0.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8996001410226": {"name": "Energen Cokelat Sereal (kering)", "calories": 433, "carbs_g": 76.7, "protein_g": 6.7, "fat_g": 10.0, "fiber_g": 3.3},
    "8888021200012": {"name": "Quaker Instant Oatmeal (kering)", "calories": 371, "carbs_g": 65.7, "protein_g": 14.3, "fat_g": 7.1, "fiber_g": 10.0},
}


def _clamp(val, hi: float) -> float:
    if val is None:
        return 0.0
    try:
        return round(max(0.0, min(hi, float(val))), 2)
    except (TypeError, ValueError):
        return 0.0


def _parse_off_product(prod: dict, code: str) -> dict | None:
    nut = prod.get("nutriments") or {}
    kcal = nut.get("energy-kcal_100g")
    if kcal is None and nut.get("energy-kj_100g") is not None:
        try:
            kcal = round(float(nut["energy-kj_100g"]) / 4.184, 1)
        except (TypeError, ValueError):
            kcal = None
    if kcal is None:
        # Estimate from macros if calories missing but macros present
        c_val = _clamp(nut.get("carbohydrates_100g"), 100.0)
        p_val = _clamp(nut.get("proteins_100g"), 100.0)
        f_val = _clamp(nut.get("fat_100g"), 100.0)
        if c_val + p_val + f_val > 0:
            kcal = round(4.0 * c_val + 4.0 * p_val + 9.0 * f_val, 1)
        else:
            return None
    name_raw = (prod.get("product_name_id") or prod.get("product_name") or "").strip()
    if not name_raw:
        return None
    brand = (prod.get("brands") or "").split(",")[0].strip()
    full_name = f"{name_raw} ({brand})" if brand and brand.lower() not in name_raw.lower() else name_raw
    fiber_raw = nut.get("fiber_100g")
    return {
        "name": full_name[:100],
        "calories": _clamp(kcal, 1000.0),
        "carbs_g": _clamp(nut.get("carbohydrates_100g"), 100.0),
        "protein_g": _clamp(nut.get("proteins_100g"), 100.0),
        "fat_g": _clamp(nut.get("fat_100g"), 100.0),
        "fiber_g": None if fiber_raw is None else _clamp(fiber_raw, 100.0),
    }


async def fetch_barcode_external(clean_code: str) -> dict | None:
    """Query multiple Open Food Facts endpoints (world v2 + Indonesia v0 + mirror) for maximum hit rate."""
    if clean_code in LOCAL_BARCODES:
        return dict(LOCAL_BARCODES[clean_code])

    endpoints = [
        f"https://world.openfoodfacts.org/api/v2/product/{clean_code}.json",
        f"https://id.openfoodfacts.org/api/v0/product/{clean_code}.json",
        f"https://world.openfoodfacts.net/api/v2/product/{clean_code}.json",
    ]
    headers = {"User-Agent": "MacroMate/3.0 (nutrition-journal)"}
    params = {"fields": "product_name,product_name_id,brands,nutriments"}

    async with httpx.AsyncClient(timeout=httpx.Timeout(10, connect=4)) as client:
        for url in endpoints:
            try:
                res = await client.get(url, params=params, headers=headers)
                if res.status_code == 404 or not res.is_success:
                    continue
                payload = res.json()
                if payload.get("status") == 1 and payload.get("product"):
                    parsed = _parse_off_product(payload["product"], clean_code)
                    if parsed:
                        return parsed
            except (httpx.HTTPError, ValueError):
                continue
    return None
