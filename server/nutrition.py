from datetime import date, datetime, timezone, timedelta
from fastapi import HTTPException

WIB = timezone(timedelta(hours=7))
ACTIVITY = dict(sedentary=1.2, light=1.375, moderate=1.55, heavy=1.725, very_heavy=1.9)
REFERENCES = [
 ("Mifflin et al. (1990)", "Persamaan estimasi energi istirahat", "10.1093/ajcn/51.2.241"),
 ("Frankenfield et al. (2005)", "Evaluasi persamaan metabolisme istirahat", "10.1016/j.jada.2005.02.005"),
 ("Trumbo et al. (2002)", "Rentang distribusi makronutrien", "10.1016/S0002-8223(02)90346-9"),
 ("Kerksick et al. (2018)", "Nutrisi untuk individu aktif", "10.1186/s12970-018-0242-y"),
 ("Thomas et al. (2016)", "Nutrisi dan performa olahraga", "10.1016/j.jand.2015.12.006"),
 ("Roza & Shizgal (1984)", "Pembanding historis Harris–Benedict", "10.1093/ajcn/40.1.168"),
 ("Pontzer et al. (2021)", "Pengeluaran energi sepanjang usia", "10.1126/science.abe5017"),
 ("Hall et al. (2011), The Lancet", "Keseimbangan energi dan perubahan berat badan dari waktu ke waktu", "10.1016/S0140-6736(11)60812-X"),
 ("Boushey et al. (2017), Proceedings of the Nutrition Society", "Identifikasi makanan dan estimasi porsi menggunakan foto", "10.1017/S0029665116002913"),
 ("Herrmann et al. (2024), Journal of Sport and Health Science", "2024 Adult Compendium of Physical Activities (nilai MET aktivitas fisik dewasa)", "10.1016/j.jshs.2023.10.010"),
 ("Garber et al. (2011), Medicine & Science in Sports & Exercise (ACSM)", "Standar ACSM kuantitas, kualitas, dan pengeluaran energi latihan fisik dewasa", "10.1249/MSS.0b013e318213fefb"),
]
NUTRIENTS = ("calories", "carbs_g", "protein_g", "fat_g")


def today():
    return datetime.now(WIB).date()


def age_of(birth, day):
    birth = date.fromisoformat(str(birth))
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def calculate(user, bio, day):
    age = age_of(user["birth_date"], day)
    if not 18 <= age <= 60:
        raise HTTPException(422, "Target otomatis tersedia untuk dewasa usia 18–60 tahun.")
    w = bio.weight_kg
    bmr = 10*w + 6.25*bio.height_cm - 5*age + (5 if user["gender"] == "male" else -161)
    tdee = bmr * ACTIVITY[bio.activity_level]
    delta = min(500, max(300, 0.15*tdee))
    energy = round(tdee + {"maintain": 0, "lose": -delta, "gain": delta}[bio.goal_type])
    if energy < 1200 or (bio.goal_type == "lose" and w/(bio.height_cm/100)**2 < 18.5):
        raise HTTPException(422, "Profil ini memerlukan penilaian individual sebelum menetapkan target energi.")
    active = bio.macro_mode == "active"
    protein = 1.8*w if active else energy*0.20/4
    fat = energy*(0.25 if active else 0.30)/9
    carbs = (energy - 4*protein - 9*fat)/4
    if carbs <= 0:
        raise HTTPException(422, "Distribusi makro tidak dapat dihitung untuk kombinasi ini.")
    refs = [0,1] + ([3,4] if active else [2])
    return dict(age_calculated=age, bmr_kcal=round(bmr,1), tdee_kcal=round(tdee,1),
                target_calories=energy, activity_multiplier=ACTIVITY[bio.activity_level],
                protein_g=round(protein,1), carbs_g=round(carbs,1), fat_g=round(fat,1),
                bmr_formula_ref="Mifflin–St Jeor (1990)",
                macro_standard_ref="Aktif · protein 1,8 g/kg dan lemak 25%" if active else "AMDR · karbohidrat 50%, protein 20%, lemak 30%",
                scientific_dois=["https://doi.org/"+REFERENCES[i][2] for i in refs])
