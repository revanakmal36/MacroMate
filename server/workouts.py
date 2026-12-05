"""Personalized activity and workout recommendations aligned with user body goals."""
from .nutrition import age_of, today

GOAL_PLANS = {
    "lose": {
        "title": ("Penurunan Lemak & Jaga Massa Otot", "Fat Loss & Muscle Preservation"),
        "summary": (
            "Kombinasi defisit kalori sedang, latihan beban untuk mempertahankan otot, dan kardio zona 2 yang ramah sendi.",
            "Combine a moderate calorie deficit, resistance training to preserve lean mass, and joint-friendly zone-2 cardio.",
        ),
        "weekly_cardio_min": (150, 250),
        "strength_days": "2–3 hari/minggu",
        "strength_days_en": "2–3 days/week",
        "daily_steps": "8.000–10.000 langkah/hari",
        "daily_steps_en": "8,000–10,000 steps/day",
        "sessions": [
            {
                "name": ("Jalan cepat / incline walk (Zona 2)", "Brisk walking / incline walk (Zone 2)"),
                "category": ("Kardio ringan–sedang", "Low–moderate cardio"),
                "frequency": ("4–5x / minggu", "4–5x / week"),
                "duration_min": 35,
                "met": 4.3,
                "tip": (
                    "Pertahankan ritme napas di mana kamu masih bisa berbicara kalimat pendek.",
                    "Keep a conversational pace where you can still speak short sentences.",
                ),
            },
            {
                "name": ("Latihan kekuatan seluruh tubuh (bodyweight / dumbbell)", "Full-body strength training (bodyweight / dumbbell)"),
                "category": ("Latihan beban", "Resistance training"),
                "frequency": ("2–3x / minggu", "2–3x / week"),
                "duration_min": 40,
                "met": 5.0,
                "tip": (
                    "Fokus pada gerakan majemuk: squat, push-up/incline push-up, row, glute bridge, dan plank.",
                    "Focus on compound moves: squats, push-ups, rows, glute bridges, and planks.",
                ),
            },
            {
                "name": ("Bersepeda santai atau berenang", "Steady cycling or swimming"),
                "category": ("Kardio ramah sendi", "Low-impact cardio"),
                "frequency": ("1–2x / minggu", "1–2x / week"),
                "duration_min": 30,
                "met": 6.0,
                "tip": (
                    "Pilihan ideal untuk menambah pengeluaran energi tanpa membebani lutut.",
                    "Ideal for increasing energy expenditure without stressing the knees.",
                ),
            },
        ],
    },
    "gain": {
        "title": ("Peningkatan Massa Otot & Kekuatan", "Lean Muscle & Strength Gain"),
        "summary": (
            "Prioritaskan latihan beban progresif dengan asupan protein cukup, didampingi kardio ringan agar surplus tetap efektif.",
            "Prioritize progressive resistance training with adequate protein, paired with light cardio so your surplus builds lean mass.",
        ),
        "weekly_cardio_min": (60, 120),
        "strength_days": "3–5 hari/minggu",
        "strength_days_en": "3–5 days/week",
        "daily_steps": "6.000–8.000 langkah/hari",
        "daily_steps_en": "6,000–8,000 steps/day",
        "sessions": [
            {
                "name": ("Latihan beban progresif (Upper / Lower atau Push-Pull-Legs)", "Progressive resistance training (Upper/Lower or Push-Pull-Legs)"),
                "category": ("Hipertrofi & kekuatan", "Hypertrophy & strength"),
                "frequency": ("3–4x / minggu", "3–4x / week"),
                "duration_min": 50,
                "met": 5.5,
                "tip": (
                    "Lakukan 3–4 set × 8–12 repetisi per gerakan; naikkan beban atau repetisi bertahap tiap 1–2 minggu.",
                    "Perform 3–4 sets of 8–12 reps per exercise; gradually increase weight or reps every 1–2 weeks.",
                ),
            },
            {
                "name": ("Latihan inti (core) & stabilitas bahu/pinggul", "Core & shoulder/hip stability"),
                "category": ("Penguatan & pencegahan cedera", "Stability & injury prevention"),
                "frequency": ("2x / minggu", "2x / week"),
                "duration_min": 20,
                "met": 3.8,
                "tip": (
                    "Plank, dead bug, face pull, dan mobilitas pinggul membantu teknik angkatan lebih aman.",
                    "Planks, dead bugs, face pulls, and hip mobility support safer lifting mechanics.",
                ),
            },
            {
                "name": ("Jalan santai atau bersepeda ringan", "Easy walking or light cycling"),
                "category": ("Kardio pemulihan", "Recovery cardio"),
                "frequency": ("2x / minggu", "2x / week"),
                "duration_min": 25,
                "met": 3.5,
                "tip": (
                    "Menjaga kesehatan jantung dan pemulihan otot tanpa membakar terlalu banyak kalori surplus.",
                    "Supports cardiovascular health and recovery without burning through your calorie surplus.",
                ),
            },
        ],
    },
    "maintain": {
        "title": ("Pemeliharaan Berat Badan & Kebugaran Menyeluruh", "Weight Maintenance & Overall Fitness"),
        "summary": (
            "Mengikuti pedoman WHO: aktivitas aerobik teratur ditambah latihan kekuatan 2x seminggu untuk kesehatan metabolik jangka panjang.",
            "Aligned with WHO guidelines: regular aerobic activity plus twice-weekly muscle strengthening for long-term metabolic health.",
        ),
        "weekly_cardio_min": (150, 210),
        "strength_days": "2–3 hari/minggu",
        "strength_days_en": "2–3 days/week",
        "daily_steps": "7.500–9.000 langkah/hari",
        "daily_steps_en": "7,500–9,000 steps/day",
        "sessions": [
            {
                "name": ("Jogging santai, jalan cepat, atau bersepeda", "Easy jogging, brisk walk, or cycling"),
                "category": ("Aerobik", "Aerobic"),
                "frequency": ("3–4x / minggu", "3–4x / week"),
                "duration_min": 35,
                "met": 5.5,
                "tip": (
                    "Pilih aktivitas yang kamu nikmati agar mudah dijaga konsistensinya tiap minggu.",
                    "Pick an activity you enjoy so weekly consistency stays effortless.",
                ),
            },
            {
                "name": ("Latihan kekuatan seluruh tubuh", "Full-body strength training"),
                "category": ("Penguatan otot", "Muscle strengthening"),
                "frequency": ("2x / minggu", "2x / week"),
                "duration_min": 40,
                "met": 5.0,
                "tip": (
                    "Latih seluruh kelompok otot utama (kaki, punggung, dada, bahu, inti) untuk menjaga massa otot dan kepadatan tulang.",
                    "Train all major muscle groups (legs, back, chest, shoulders, core) to maintain muscle mass and bone density.",
                ),
            },
            {
                "name": ("Peregangan, yoga, atau mobilitas", "Stretching, yoga, or mobility"),
                "category": ("Fleksibilitas & pemulihan", "Flexibility & recovery"),
                "frequency": ("2–3x / minggu", "2–3x / week"),
                "duration_min": 20,
                "met": 2.5,
                "tip": (
                    "Membantu mengurangi kaku akibat duduk lama dan meningkatkan kualitas tidur.",
                    "Helps relieve stiffness from prolonged sitting and supports better sleep quality.",
                ),
            },
        ],
    },
}


def recommend_workouts(profile: dict, language: str = "id") -> dict:
    en = language == "en"
    idx = 1 if en else 0
    goal = profile["goal_type"]
    activity = profile["activity_level"]
    weight = float(profile["weight_kg"])
    height_m = float(profile["height_cm"]) / 100.0
    bmi = round(weight / (height_m * height_m), 1)
    age = age_of(profile["birth_date"], today())

    plan = GOAL_PLANS.get(goal, GOAL_PLANS["maintain"])
    # Scale session duration gently for sedentary beginners.
    dur_scale = 0.75 if activity == "sedentary" else (0.9 if activity == "light" else 1.0)

    sessions = []
    for s in plan["sessions"]:
        dur = max(15, int(round((s["duration_min"] * dur_scale) / 5.0) * 5))
        kcal = int(round(s["met"] * weight * (dur / 60.0)))
        sessions.append(
            {
                "name": s["name"][idx],
                "category": s["category"][idx],
                "frequency": s["frequency"][idx],
                "duration_min": dur,
                "estimated_kcal": kcal,
                "tip": s["tip"][idx],
            }
        )

    notes = []
    if activity == "sedentary":
        notes.append(
            "Karena aktivitas harianmu saat ini sedenter, mulai perlahan dengan durasi lebih singkat di 2 minggu pertama lalu tingkatkan bertahap."
            if not en
            else "Since your current daily activity is sedentary, start gradually with shorter sessions for the first 2 weeks and build up."
        )
    if bmi >= 30:
        notes.append(
            "Untuk melindungi sendi lutut dan pergelangan kaki, utamakan kardio rendah benturan seperti jalan kaki, sepeda statis, atau berenang."
            if not en
            else "To protect knees and ankles, prioritize low-impact cardio such as walking, stationary cycling, or swimming."
        )
    elif bmi < 18.5:
        notes.append(
            "BMI berada di bawah 18,5; utamakan latihan kekuatan ringan–sedang dan pastikan asupan energi mencukupi sebelum menambah kardio."
            if not en
            else "Your BMI is below 18.5; prioritize light-to-moderate strength training and adequate energy intake before adding cardio."
        )
    if age >= 45:
        notes.append(
            "Selalu lakukan pemanasan dinamis 5–10 menit dan berikan jeda istirahat minimal 48 jam antar sesi latihan beban otot yang sama."
            if not en
            else "Always include a 5–10 minute dynamic warm-up and allow at least 48 hours of recovery between strength sessions for the same muscle group."
        )
    notes.append(
        "Hentikan latihan jika muncul nyeri tajam, pusing, atau sesak napas. Panduan ini bersifat edukasi umum (berbasis WHO 2020), bukan resep medis."
        if not en
        else "Stop exercising if you feel sharp pain, dizziness, or shortness of breath. This is general guidance (based on WHO 2020), not a medical prescription."
    )

    return {
        "goal_type": goal,
        "activity_level": activity,
        "bmi": bmi,
        "title": plan["title"][idx],
        "summary": plan["summary"][idx],
        "weekly_cardio_min": list(plan["weekly_cardio_min"]),
        "strength_days": plan["strength_days_en" if en else "strength_days"],
        "daily_steps": plan["daily_steps_en" if en else "daily_steps"],
        "sessions": sessions,
        "safety_notes": notes,
        "reference": {
            "name": "WHO Guidelines on Physical Activity and Sedentary Behaviour (2020)",
            "url": "https://www.who.int/publications/i/item/9789240015128",
        },
    }
