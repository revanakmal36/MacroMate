"""Built-in Pan-Asian packaged food/drink barcode catalog, QR URL / GS1 Digital Link parser,
and global + all-Asia multi-source barcode lookup (Open Food Facts World/Regional + USDA FDC)."""
import asyncio
import re
from urllib.parse import parse_qs, unquote, urlparse
import httpx

# Curated popular Indonesian & Pan-Asian packaged foods & beverages (nutrition per 100 g or 100 ml).
# Checked first for 0 ms instant hit before querying global/regional Open Food Facts & USDA FDC APIs.
LOCAL_BARCODES: dict[str, dict] = {
    # === Indonesia (GS1 899 / 0896) ===
    # Dairy & Plant Milk
    "8998009010101": {"name": "Ultra Milk Full Cream", "calories": 60, "carbs_g": 4.8, "protein_g": 3.2, "fat_g": 3.2, "fiber_g": 0.0},
    "8998009010125": {"name": "Ultra Milk Cokelat", "calories": 76, "carbs_g": 11.2, "protein_g": 3.2, "fat_g": 2.4, "fiber_g": 0.4},
    "8998009010200": {"name": "Ultra Milk Low Fat High Calcium", "calories": 44, "carbs_g": 5.2, "protein_g": 3.2, "fat_g": 1.2, "fiber_g": 0.0},
    "8998009010156": {"name": "Ultra Milk Stroberi", "calories": 72, "carbs_g": 10.4, "protein_g": 3.2, "fat_g": 2.0, "fiber_g": 0.0},
    "8992696404441": {"name": "Bear Brand Susu Steril", "calories": 63, "carbs_g": 4.7, "protein_g": 3.2, "fat_g": 3.7, "fiber_g": 0.0},
    "8991906101019": {"name": "Yakult Minuman Susu Fermentasi", "calories": 77, "carbs_g": 18.5, "protein_g": 1.5, "fat_g": 0.0, "fiber_g": 0.0},
    "8992753101015": {"name": "Frisian Flag UHT Full Cream", "calories": 62, "carbs_g": 4.9, "protein_g": 3.1, "fat_g": 3.3, "fiber_g": 0.0},
    "8992753101022": {"name": "Frisian Flag UHT Cokelat", "calories": 74, "carbs_g": 11.0, "protein_g": 2.7, "fat_g": 2.2, "fiber_g": 0.4},
    "8997009510014": {"name": "Greenfields Fresh Milk Full Cream", "calories": 64, "carbs_g": 4.8, "protein_g": 3.2, "fat_g": 3.6, "fiber_g": 0.0},
    "8997009510021": {"name": "Greenfields Fresh Milk Low Fat", "calories": 43, "carbs_g": 4.8, "protein_g": 3.2, "fat_g": 1.2, "fiber_g": 0.0},
    "8992775001011": {"name": "Diamond UHT Full Cream Milk", "calories": 60, "carbs_g": 4.5, "protein_g": 3.0, "fat_g": 3.5, "fiber_g": 0.0},
    "8993560021116": {"name": "Cimory Yogurt Drink Original", "calories": 76, "carbs_g": 13.6, "protein_g": 2.4, "fat_g": 1.2, "fiber_g": 0.4},
    "8993560021123": {"name": "Cimory Yogurt Drink Strawberry", "calories": 76, "carbs_g": 14.0, "protein_g": 2.4, "fat_g": 1.2, "fiber_g": 0.4},
    "8993560021130": {"name": "Cimory Yogurt Drink Blueberry", "calories": 76, "carbs_g": 14.0, "protein_g": 2.4, "fat_g": 1.2, "fiber_g": 0.4},
    "8993560023011": {"name": "Cimory Yogurt Squeeze Original", "calories": 100, "carbs_g": 15.8, "protein_g": 3.3, "fat_g": 2.5, "fiber_g": 0.8},
    "8997236480012": {"name": "Oatside Barista Blend Oat Milk", "calories": 62, "carbs_g": 7.5, "protein_g": 1.0, "fat_g": 3.0, "fiber_g": 0.8},
    "8997236480029": {"name": "Oatside Chocolate Oat Milk", "calories": 73, "carbs_g": 11.0, "protein_g": 1.4, "fat_g": 2.5, "fiber_g": 1.1},
    "8851028003018": {"name": "V-Soy Multi-Grain Soy Milk", "calories": 65, "carbs_g": 7.5, "protein_g": 3.5, "fat_g": 2.5, "fiber_g": 1.0},
    "8992696411227": {"name": "Milo Active-Go UHT", "calories": 78, "carbs_g": 12.2, "protein_g": 2.8, "fat_g": 2.2, "fiber_g": 0.5},
    # Tea, Coffee, Isotonic & Juices
    "8996006856026": {"name": "Teh Botol Sosro Original", "calories": 36, "carbs_g": 9.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8996006856019": {"name": "Teh Botol Sosro Tawar", "calories": 0, "carbs_g": 0.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8996001600269": {"name": "Teh Pucuk Harum Melati", "calories": 32, "carbs_g": 8.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8998009010507": {"name": "Teh Kotak Melati", "calories": 36, "carbs_g": 9.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8997035600017": {"name": "Pocari Sweat Minuman Isotonik", "calories": 28, "carbs_g": 6.8, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8992761136024": {"name": "Hydro Coco Air Kelapa Asli", "calories": 24, "carbs_g": 6.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8991002101234": {"name": "Good Day Cappuccino", "calories": 72, "carbs_g": 13.5, "protein_g": 1.2, "fat_g": 1.6, "fiber_g": 0.0},
    "8998866107013": {"name": "Golda Coffee Dolce Latte", "calories": 65, "carbs_g": 11.5, "protein_g": 1.0, "fat_g": 1.5, "fiber_g": 0.0},
    "8992696401013": {"name": "Nescafe Original Kaleng", "calories": 55, "carbs_g": 9.5, "protein_g": 1.2, "fat_g": 1.3, "fiber_g": 0.0},
    "8999999036249": {"name": "Buavita Jus Jeruk / Mangga", "calories": 48, "carbs_g": 12.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.4},
    "8998866106016": {"name": "Floridina Minuman Jeruk Bulir", "calories": 40, "carbs_g": 10.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.3},
    "8996001600146": {"name": "Le Minerale Air Mineral", "calories": 0, "carbs_g": 0.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "8886008101053": {"name": "Aqua Air Mineral", "calories": 0, "carbs_g": 0.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    # Instant Noodles & Staples
    "089686043204": {"name": "Indomie Mi Goreng Original (kering)", "calories": 470, "carbs_g": 63.5, "protein_g": 9.4, "fat_g": 19.8, "fiber_g": 2.4},
    "89686043204": {"name": "Indomie Mi Goreng Original (kering)", "calories": 470, "carbs_g": 63.5, "protein_g": 9.4, "fat_g": 19.8, "fiber_g": 2.4},
    "8998866200578": {"name": "Indomie Mi Goreng Original (kering)", "calories": 470, "carbs_g": 63.5, "protein_g": 9.4, "fat_g": 19.8, "fiber_g": 2.4},
    "089686170726": {"name": "Indomie Mi Goreng Rendang (kering)", "calories": 462, "carbs_g": 61.5, "protein_g": 9.9, "fat_g": 19.8, "fiber_g": 2.2},
    "8998866200301": {"name": "Indomie Rasa Soto Mie (kering)", "calories": 443, "carbs_g": 64.3, "protein_g": 10.0, "fat_g": 15.7, "fiber_g": 2.8},
    "8998866200318": {"name": "Indomie Rasa Ayam Bawang (kering)", "calories": 449, "carbs_g": 63.8, "protein_g": 10.1, "fat_g": 17.4, "fiber_g": 2.9},
    "8998866200011": {"name": "Mie Sedaap Goreng Original (kering)", "calories": 467, "carbs_g": 63.3, "protein_g": 10.0, "fat_g": 18.9, "fiber_g": 2.2},
    "8998866200028": {"name": "Mie Sedaap Rasa Soto (kering)", "calories": 440, "carbs_g": 62.7, "protein_g": 9.3, "fat_g": 16.0, "fiber_g": 2.7},
    "8992702000018": {"name": "Sari Roti Tawar Kupas", "calories": 270, "carbs_g": 51.0, "protein_g": 8.5, "fat_g": 3.5, "fiber_g": 2.5},
    "8992702000100": {"name": "Sari Roti Tawar Gandum", "calories": 258, "carbs_g": 45.0, "protein_g": 9.5, "fat_g": 4.2, "fiber_g": 5.5},
    "8996001410226": {"name": "Energen Cokelat Sereal (kering)", "calories": 433, "carbs_g": 76.7, "protein_g": 6.7, "fat_g": 10.0, "fiber_g": 3.3},
    "8888021200012": {"name": "Quaker Instant Oatmeal (kering)", "calories": 371, "carbs_g": 65.7, "protein_g": 14.3, "fat_g": 7.1, "fiber_g": 10.0},
    # Snacks, Bars & Packaged Protein
    "8993560028016": {"name": "Kanzler Singles Sosis Original", "calories": 246, "carbs_g": 7.7, "protein_g": 12.3, "fat_g": 18.5, "fiber_g": 0.0},
    "8993560028023": {"name": "Kanzler Singles Sosis Keju", "calories": 262, "carbs_g": 7.7, "protein_g": 12.3, "fat_g": 20.0, "fiber_g": 0.0},
    "8992802612018": {"name": "Fitbar Chocolate Multigrain", "calories": 409, "carbs_g": 68.2, "protein_g": 9.1, "fat_g": 13.6, "fiber_g": 4.5},
    "8997035601014": {"name": "Soyjoy Strawberry Soy Bar", "calories": 467, "carbs_g": 43.3, "protein_g": 16.7, "fat_g": 26.7, "fiber_g": 10.0},
    "8991001100016": {"name": "SilverQueen Cashew Milk Chocolate", "calories": 554, "carbs_g": 52.3, "protein_g": 9.2, "fat_g": 33.8, "fiber_g": 3.1},
    "8996001301128": {"name": "Beng-Beng Wafer Caramel", "calories": 480, "carbs_g": 64.0, "protein_g": 4.0, "fat_g": 24.0, "fiber_g": 4.0},
    "8996001300114": {"name": "Roma Biskuit Kelapa", "calories": 481, "carbs_g": 70.4, "protein_g": 7.4, "fat_g": 18.5, "fiber_g": 3.7},
    "089686598209": {"name": "Chitato Keripik Kentang Sapi Panggang", "calories": 533, "carbs_g": 53.3, "protein_g": 6.7, "fat_g": 33.3, "fiber_g": 3.3},
    "089686599015": {"name": "Qtela Keripik Singkong Original", "calories": 500, "carbs_g": 65.0, "protein_g": 3.3, "fat_g": 25.0, "fiber_g": 3.3},
    "8992775710012": {"name": "Kacang Garuda Kacang Atom / Kulit", "calories": 550, "carbs_g": 25.0, "protein_g": 25.0, "fat_g": 40.0, "fiber_g": 8.0},
    "7622300336738": {"name": "Oreo Biskuit Sandwich Vanilla", "calories": 474, "carbs_g": 71.1, "protein_g": 5.3, "fat_g": 18.4, "fiber_g": 2.6},
    "8993175535885": {"name": "Nabati Richeese Wafer Keju", "calories": 500, "carbs_g": 65.0, "protein_g": 5.0, "fat_g": 25.0, "fiber_g": 2.0},
    "8992760221011": {"name": "Tango Wafer Cokelat", "calories": 500, "carbs_g": 65.0, "protein_g": 5.0, "fat_g": 25.0, "fiber_g": 2.5},

    # === East Asia: Japan (JAN 45/49), South Korea (880), China/Taiwan/HK (690-699, 471, 489) ===
    "4901085614723": {"name": "Ito En Oi Ocha Unsweetened Green Tea", "calories": 0, "carbs_g": 0.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "4987035332510": {"name": "Otsuka Pocari Sweat (Japan)", "calories": 25, "carbs_g": 6.2, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
    "4901005510012": {"name": "Glico Pocky Chocolate", "calories": 500, "carbs_g": 67.5, "protein_g": 8.5, "fat_g": 21.8, "fiber_g": 2.5},
    "4902105245705": {"name": "Nissin Cup Noodles Original (dry)", "calories": 452, "carbs_g": 57.1, "protein_g": 13.5, "fat_g": 18.7, "fiber_g": 3.1},
    "4901340689213": {"name": "Calpis Water (Japan)", "calories": 43, "carbs_g": 11.0, "protein_g": 0.3, "fat_g": 0.0, "fiber_g": 0.0},
    "8801043014830": {"name": "Nongshim Shin Ramyun (dry)", "calories": 425, "carbs_g": 68.3, "protein_g": 8.3, "fat_g": 13.3, "fiber_g": 3.3},
    "8801073113428": {"name": "Samyang Buldak Hot Chicken Ramen (dry)", "calories": 379, "carbs_g": 60.7, "protein_g": 8.6, "fat_g": 11.4, "fiber_g": 2.9},
    "8801104210010": {"name": "Binggrae Banana Flavored Milk", "calories": 87, "carbs_g": 13.0, "protein_g": 2.5, "fat_g": 2.8, "fiber_g": 0.0},
    "8801117691202": {"name": "Orion Choco Pie Original", "calories": 438, "carbs_g": 64.1, "protein_g": 5.1, "fat_g": 17.9, "fiber_g": 1.3},
    "4891028162018": {"name": "Vitasoy Original Soya Bean Milk", "calories": 54, "carbs_g": 6.8, "protein_g": 3.0, "fat_g": 1.6, "fiber_g": 0.5},
    "6901028180405": {"name": "Wanglaoji Herbal Tea", "calories": 36, "carbs_g": 9.0, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},

    # === South Asia: India (890) ===
    "8901058851298": {"name": "Maggi 2-Minute Masala Noodles (dry)", "calories": 427, "carbs_g": 63.5, "protein_g": 8.0, "fat_g": 15.7, "fiber_g": 3.6},
    "8901719110016": {"name": "Parle-G Original Gluco Biscuits", "calories": 451, "carbs_g": 78.2, "protein_g": 6.5, "fat_g": 12.5, "fiber_g": 2.0},
    "8901262010016": {"name": "Amul Taaza Toned Milk", "calories": 58, "carbs_g": 4.7, "protein_g": 3.0, "fat_g": 3.0, "fiber_g": 0.0},

    # === West Asia / Middle East (628 Saudi, 629 UAE, 869 Turkey) ===
    "6281007001014": {"name": "Almarai Fresh Milk Full Fat", "calories": 60, "carbs_g": 4.7, "protein_g": 3.1, "fat_g": 3.0, "fiber_g": 0.0},
    "8690504015505": {"name": "Ulker Chocolate Wafer (Cikolatali Gofret)", "calories": 530, "carbs_g": 58.0, "protein_g": 6.8, "fat_g": 29.5, "fiber_g": 3.2},
}

# GS1 prefix -> regional Open Food Facts subdomain (covers ALL of Asia + major global regions)
_GS1_REGION_MAP: list[tuple[tuple[str, ...], str]] = [
    # East Asia
    (("45", "49"), "jp"),
    (("880",), "kr"),
    (("690", "691", "692", "693", "694", "695", "696", "697", "698", "699"), "cn"),
    (("471",), "tw"),
    (("489",), "hk"),
    # South Asia
    (("890",), "in"),
    (("896",), "pk"),
    (("479",), "lk"),
    # Southeast Asia
    (("899",), "id"),
    (("885",), "th"),
    (("888",), "sg"),
    (("955",), "my"),
    (("893",), "vn"),
    (("480",), "ph"),
    # West Asia / Middle East
    (("628",), "sa"),
    (("629",), "ae"),
    (("868", "869"), "tr"),
    (("729",), "il"),
    (("625",), "jo"),
    (("528",), "lb"),
    (("626",), "ir"),
    # Central Asia
    (("487",), "kz"),
    (("478",), "uz"),
    # Americas, Europe, Oceania
    (("00", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13"), "us"),
    (("30", "31", "32", "33", "34", "35", "36", "37"), "fr"),
    (("40", "41", "42", "43", "44"), "de"),
    (("50",), "uk"),
    (("84",), "es"),
    (("80", "81", "82", "83"), "it"),
    (("93",), "au"),
    (("789", "790"), "br"),
]


def _clamp(val, hi: float) -> float:
    if val is None:
        return 0.0
    try:
        return round(max(0.0, min(hi, float(val))), 2)
    except (TypeError, ValueError):
        return 0.0


def extract_barcode_from_raw(raw: str) -> tuple[str | None, str | None]:
    """Parse plain barcode digits, GS1-128 / DataMatrix strings, or QR Code URLs (GS1 Digital Link,
    Open Food Facts URLs, or general international product URLs).

    Returns (clean_gtin_8_to_14_digits, fallback_search_query_from_url_slug).
    """
    text = unquote((raw or "").strip())
    if not text:
        return None, None

    # 1. Plain digits (with optional spaces/dashes)
    digits_only = re.sub(r"[\s\-]", "", text)
    if re.fullmatch(r"\d{8,14}", digits_only):
        return digits_only, None

    # 2. GS1-128 / DataMatrix AI (01) format e.g. (01)04902201234567 or ]d20104902201234567
    m_ai = re.search(r"(?:\(01\)|\]d201|\x1d01|^01)(\d{14})", text)
    if m_ai:
        gtin14 = m_ai.group(1)
        return (gtin14[1:] if gtin14.startswith("0") else gtin14), None

    # 3. URL-based QR code (GS1 Digital Link, Open Food Facts, brand product QR)
    if re.match(r"^https?://", text, re.IGNORECASE) or "/" in text:
        parsed = urlparse(text if re.match(r"^https?://", text, re.IGNORECASE) else "https://" + text)
        path = parsed.path or ""
        qs = parse_qs(parsed.query or "")

        # 3a. GS1 Digital Link path: /01/<gtin> or /gtin/<gtin> or /product/<gtin>
        m_gs1 = re.search(r"/(?:01|gtin|ean|upc|jan|barcode|product|products|p|item)/(\d{8,14})(?:/|$|\?)", path, re.IGNORECASE)
        if m_gs1:
            code = m_gs1.group(1)
            return (code[1:] if len(code) == 14 and code.startswith("0") else code), None

        # 3b. Query params: ?01=... / ?gtin=... / ?ean=... / ?barcode=... / ?code=... / ?jan=...
        for key in ("01", "gtin", "ean", "upc", "jan", "barcode", "code", "sku", "id"):
            vals = qs.get(key) or qs.get(key.upper())
            if vals:
                cand = re.sub(r"\D", "", vals[0])
                if 8 <= len(cand) <= 14:
                    return (cand[1:] if len(cand) == 14 and cand.startswith("0") else cand), None

        # 3c. Any standalone 8-14 digit token in path segments (common in JP/KR/CN/EU product QR URLs)
        for seg in reversed([s for s in path.split("/") if s]):
            m_seg = re.search(r"(?<!\d)(\d{8,14})(?!\d)", seg)
            if m_seg:
                cand = m_seg.group(1)
                return (cand[1:] if len(cand) == 14 and cand.startswith("0") else cand), None

        # 3d. Fallback: extract clean product keywords from URL slug (safe, no outbound fetch to arbitrary URL)
        slug_parts = []
        for seg in path.split("/"):
            clean_seg = re.sub(r"\.(html?|php|aspx?)$", "", seg, flags=re.IGNORECASE)
            if clean_seg and clean_seg.lower() not in {"product", "products", "item", "items", "p", "en", "id", "ja", "ko", "zh", "qr", "info", "food", "drink"}:
                words_in_seg = re.sub(r"[-_]+", " ", clean_seg).strip()
                if len(words_in_seg) >= 3 and not words_in_seg.isdigit():
                    slug_parts.append(words_in_seg)
        if slug_parts:
            return None, slug_parts[-1][:80]
        return None, None

    # 4. Fallback: extract any 8-14 digit number embedded in arbitrary text
    m_any = re.search(r"(?<!\d)(\d{8,14})(?!\d)", text)
    if m_any:
        cand = m_any.group(1)
        return (cand[1:] if len(cand) == 14 and cand.startswith("0") else cand), None

    return None, None


def _barcode_variants(clean_code: str) -> list[str]:
    """Generate global UPC-A / EAN-13 / JAN-13 / GTIN-14 equivalent variants so Asian, US, and EU codes all hit."""
    variants = [clean_code]
    if len(clean_code) == 12:
        variants.append("0" + clean_code)
    elif len(clean_code) == 13 and clean_code.startswith("0"):
        variants.append(clean_code[1:])
    elif len(clean_code) == 14 and clean_code.startswith("0"):
        variants.append(clean_code[1:])
        if clean_code.startswith("00"):
            variants.append(clean_code[2:])
    return list(dict.fromkeys(variants))


def _regional_subdomain(code: str) -> str | None:
    norm = code[1:] if len(code) == 14 and code.startswith("0") else code
    if len(norm) == 12:
        norm = "0" + norm
    for prefixes, sub in _GS1_REGION_MAP:
        for p in prefixes:
            if norm.startswith(p):
                return sub
    return None


def _parse_off_product(prod: dict, code: str, preferred_lang: str = "id") -> dict | None:
    nut = prod.get("nutriments") or {}
    kcal = nut.get("energy-kcal_100g")
    if kcal is None and nut.get("energy-kj_100g") is not None:
        try:
            kcal = round(float(nut["energy-kj_100g"]) / 4.184, 1)
        except (TypeError, ValueError):
            kcal = None
    if kcal is None:
        c_val = _clamp(nut.get("carbohydrates_100g"), 100.0)
        p_val = _clamp(nut.get("proteins_100g"), 100.0)
        f_val = _clamp(nut.get("fat_100g"), 100.0)
        if c_val + p_val + f_val > 0:
            kcal = round(4.0 * c_val + 4.0 * p_val + 9.0 * f_val, 1)
        else:
            return None

    lang_key = f"product_name_{(preferred_lang or 'en').split('-')[0].lower()}"
    name_raw = (
        prod.get(lang_key)
        or prod.get("product_name_en")
        or prod.get("product_name")
        or prod.get("product_name_id")
        or prod.get("product_name_ja")
        or prod.get("product_name_ko")
        or prod.get("product_name_zh")
        or prod.get("product_name_ar")
        or prod.get("product_name_fr")
        or prod.get("product_name_es")
        or ""
    ).strip()
    if not name_raw:
        return None
    brand = (prod.get("brands") or "").split(",")[0].strip()
    full_name = f"{name_raw} ({brand})" if brand and brand.lower() not in name_raw.lower() else name_raw
    def _opt_num(key: str, scale: float = 1.0, cap: float = 100000.0, small_thresh: float | None = None):
        raw = nut.get(key)
        if raw is None:
            return None
        try:
            v = float(raw)
        except (TypeError, ValueError):
            return None
        if v < 0:
            return None
        if small_thresh is None or v <= small_thresh:
            v = v * scale
        return _clamp(v, cap)

    fiber_raw = nut.get("fiber_100g")
    sodium_mg = _opt_num("sodium_100g", 1000.0, 100000.0, small_thresh=100.0)
    if sodium_mg is None:
        sodium_mg = _opt_num("salt_100g", 400.0, 100000.0, small_thresh=100.0)
    return {
        "name": full_name[:100],
        "calories": _clamp(kcal, 1000.0),
        "carbs_g": _clamp(nut.get("carbohydrates_100g"), 100.0),
        "protein_g": _clamp(nut.get("proteins_100g"), 100.0),
        "fat_g": _clamp(nut.get("fat_100g"), 100.0),
        "fiber_g": None if fiber_raw is None else _clamp(fiber_raw, 100.0),
        "sugar_g": _opt_num("sugars_100g", 1.0, 100.0),
        "sodium_mg": sodium_mg,
        "magnesium_mg": _opt_num("magnesium_100g", 1000.0, 5000.0, small_thresh=5.0),
        "potassium_mg": _opt_num("potassium_100g", 1000.0, 20000.0, small_thresh=20.0),
        "calcium_mg": _opt_num("calcium_100g", 1000.0, 10000.0, small_thresh=10.0),
        "iron_mg": _opt_num("iron_100g", 1000.0, 500.0, small_thresh=0.5),
        "vitamin_d_mcg": _opt_num("vitamin-d_100g", 1_000_000.0, 500.0, small_thresh=0.005),
        "vitamin_c_mg": _opt_num("vitamin-c_100g", 1000.0, 5000.0, small_thresh=5.0),
        "vitamin_b12_mcg": _opt_num("vitamin-b12_100g", 1_000_000.0, 1000.0, small_thresh=0.005),
    }


def _parse_usda_branded(food: dict) -> dict | None:
    name_raw = (food.get("description") or "").strip().title()
    if not name_raw:
        return None
    brand = (food.get("brandOwner") or food.get("brandName") or "").strip().title()
    full_name = f"{name_raw} ({brand})" if brand and brand.lower() not in name_raw.lower() else name_raw
    nut_map = {}
    for n in food.get("foodNutrients") or []:
        num = str(n.get("nutrientNumber") or "")
        val = n.get("value")
        if val is not None:
            nut_map[num] = float(val)
    kcal = nut_map.get("208")
    carbs = nut_map.get("205", 0.0)
    prot = nut_map.get("203", 0.0)
    fat = nut_map.get("204", 0.0)
    fiber = nut_map.get("291")
    if kcal is None:
        if carbs + prot + fat > 0:
            kcal = round(4.0 * carbs + 4.0 * prot + 9.0 * fat, 1)
        else:
            return None
    def _u(num: str, cap: float):
        val = nut_map.get(num)
        return None if val is None else _clamp(val, cap)

    return {
        "name": full_name[:100],
        "calories": _clamp(kcal, 1000.0),
        "carbs_g": _clamp(carbs, 100.0),
        "protein_g": _clamp(prot, 100.0),
        "fat_g": _clamp(fat, 100.0),
        "fiber_g": None if fiber is None else _clamp(fiber, 100.0),
        "sugar_g": _u("269", 100.0),
        "sodium_mg": _u("307", 100000.0),
        "magnesium_mg": _u("304", 5000.0),
        "potassium_mg": _u("306", 20000.0),
        "calcium_mg": _u("301", 10000.0),
        "iron_mg": _u("303", 500.0),
        "vitamin_d_mcg": _u("328", 500.0),
        "vitamin_c_mg": _u("401", 5000.0),
        "vitamin_b12_mcg": _u("418", 1000.0),
    }


async def _query_off_endpoint(client: httpx.AsyncClient, url: str, params: dict, headers: dict, code: str, preferred_lang: str) -> dict | None:
    try:
        res = await client.get(url, params=params, headers=headers)
        if res.status_code == 404 or not res.is_success:
            return None
        payload = res.json()
        if payload.get("status") == 1 and payload.get("product"):
            return _parse_off_product(payload["product"], code, preferred_lang)
    except (httpx.HTTPError, ValueError):
        return None
    return None


async def _query_usda_barcode(client: httpx.AsyncClient, code: str, headers: dict) -> dict | None:
    try:
        res = await client.get(
            "https://api.nal.usda.gov/fdc/v1/foods/search",
            params={"query": code, "dataType": "Branded", "pageSize": 1, "api_key": "DEMO_KEY"},
            headers=headers,
        )
        if res.is_success:
            foods = res.json().get("foods") or []
            if foods:
                parsed = _parse_usda_branded(foods[0])
                if parsed:
                    parsed["source_override"] = "usda"
                    return parsed
    except (httpx.HTTPError, ValueError):
        return None
    return None


async def fetch_barcode_external(clean_code: str, preferred_lang: str = "id") -> dict | None:
    """Global + All-Asia barcode lookup: local Pan-Asian cache -> concurrent World/Regional Open Food Facts -> USDA FDC Branded."""
    variants = _barcode_variants(clean_code)
    for code in variants:
        if code in LOCAL_BARCODES:
            return dict(LOCAL_BARCODES[code])

    headers = {"User-Agent": "MacroMate/4.2 (global-asian-nutrition-journal)"}
    fields = "product_name,product_name_id,product_name_en,product_name_zh,product_name_ja,product_name_ko,product_name_es,product_name_fr,product_name_ar,brands,nutriments"
    params = {"fields": fields}

    primary = variants[0]
    reg = _regional_subdomain(primary)
    endpoints = [f"https://world.openfoodfacts.org/api/v2/product/{primary}.json"]
    if reg:
        endpoints.append(f"https://{reg}.openfoodfacts.org/api/v2/product/{primary}.json")
    if len(variants) > 1:
        endpoints.append(f"https://world.openfoodfacts.org/api/v2/product/{variants[1]}.json")

    async with httpx.AsyncClient(timeout=httpx.Timeout(6.5, connect=2.5)) as client:
        tasks = [
            _query_off_endpoint(client, url, params, headers, primary, preferred_lang)
            for url in endpoints
        ]
        tasks.append(_query_usda_barcode(client, primary, headers))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for item in results:
            if isinstance(item, dict) and item:
                return item
    return None


async def search_official_off(query: str, preferred_lang: str = "id") -> dict | None:
    """Fast lookup on Open Food Facts Global for verifying nutrition of scanned foods or product QR slugs."""
    term = (query or "").strip()
    if len(term) < 3:
        return None
    headers = {"User-Agent": "MacroMate/4.2 (global-asian-nutrition-journal)"}
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(2.5, connect=1.2)) as client:
            res = await client.get(
                "https://world.openfoodfacts.org/cgi/search.pl",
                params={
                    "search_terms": term,
                    "search_simple": 1,
                    "action": "process",
                    "json": 1,
                    "page_size": 3,
                    "fields": "product_name,product_name_id,product_name_en,product_name_zh,product_name_ja,product_name_ko,product_name_es,product_name_fr,product_name_ar,brands,nutriments",
                },
                headers=headers,
            )
            if not res.is_success:
                return None
            for prod in res.json().get("products") or []:
                parsed = _parse_off_product(prod, "", preferred_lang)
                if parsed and parsed["calories"] > 0:
                    return parsed
    except (httpx.HTTPError, ValueError):
        return None
    return None
