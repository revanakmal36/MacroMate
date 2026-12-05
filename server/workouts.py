"""Personalized activity & workout recommendations with step-by-step tutorials and Google/YouTube links."""
from urllib.parse import quote_plus
from .nutrition import age_of, today


def _links(query: str) -> dict:
    q = quote_plus(query)
    return {
        "google_url": f"https://www.google.com/search?q={q}",
        "youtube_url": f"https://www.youtube.com/results?search_query={q}",
    }


def _ex(name_id, name_en, sets_id, sets_en, steps_id, steps_en, search_id, search_en):
    return {
        "name": (name_id, name_en),
        "sets_reps": (sets_id, sets_en),
        "tutorial": (steps_id, steps_en),
        "search": (search_id, search_en),
    }


GOAL_PLANS = {
    "lose": {
        "title": ("Penurunan Lemak & Jaga Massa Otot", "Fat Loss & Muscle Preservation"),
        "summary": (
            "Kombinasi defisit kalori sedang, latihan beban untuk mempertahankan otot, dan kardio zona 2 yang ramah sendi.",
            "Combine a moderate calorie deficit, resistance training to preserve lean mass, and joint-friendly zone-2 cardio.",
        ),
        "weekly_cardio_min": (150, 250),
        "strength_days": ("2–3 hari/minggu", "2–3 days/week"),
        "daily_steps": ("8.000–10.000 langkah/hari", "8,000–10,000 steps/day"),
        "sessions": [
            {
                "name": ("Jalan Cepat / Incline Walk (Zona 2)", "Brisk Walking / Incline Walk (Zone 2)"),
                "category": ("Kardio pembakaran lemak", "Fat-burning cardio"),
                "frequency": ("4–5x / minggu", "4–5x / week"),
                "duration_min": 35,
                "met": 4.3,
                "tip": (
                    "Jaga ritme napas di mana kamu masih bisa berbicara kalimat pendek tanpa terengah-engah.",
                    "Keep a conversational pace where you can still speak short sentences comfortably.",
                ),
                "exercises": [
                    _ex(
                        "Pemanasan Jalan Santai & Ayun Lengan", "Warm-up Easy Walk & Arm Swings",
                        "5 menit", "5 minutes",
                        ["Mulai berjalan santai untuk menaikkan suhu tubuh.", "Ayunkan lengan rileks, bahu turun, pandangan ke depan."],
                        ["Start walking at an easy pace to warm up.", "Swing arms naturally with relaxed shoulders and eyes forward."],
                        "tutorial pemanasan jalan cepat yang benar", "proper brisk walking warm up tutorial",
                    ),
                    _ex(
                        "Jalan Cepat Tempo Stabil (Incline / Datar)", "Steady Brisk Walk (Flat / Incline)",
                        "25 menit", "25 minutes",
                        ["Langkahkan kaki lebih cepat dengan tumit menyentuh tanah lebih dulu lalu dorong lewat jari kaki.", "Jika di treadmill, atur kemiringan (incline) 3–6% dengan kecepatan 4,5–5,5 km/jam."],
                        ["Walk briskly rolling heel-to-toe with active arm drive.", "On a treadmill, set 3–6% incline at 4.5–5.5 km/h."],
                        "teknik jalan cepat membakar lemak zona 2", "zone 2 brisk incline walking technique",
                    ),
                    _ex(
                        "Pendinginan & Peregangan Betis", "Cooldown & Calf Stretch",
                        "5 menit", "5 minutes",
                        ["Turunkan kecepatan bertahap selama 3 menit.", "Regangkan betis dan hamstring masing-masing 30 detik per sisi."],
                        ["Gradually slow your pace for 3 minutes.", "Stretch calves and hamstrings for 30 seconds each side."],
                        "peregangan pendinginan setelah jalan kaki", "post walk cooldown stretches",
                    ),
                ],
            },
            {
                "name": ("Latihan Kekuatan Seluruh Tubuh", "Full-Body Strength Circuit"),
                "category": ("Latihan beban & jaga otot", "Resistance & muscle retention"),
                "frequency": ("2–3x / minggu", "2–3x / week"),
                "duration_min": 40,
                "met": 5.0,
                "tip": (
                    "Istirahat 60–90 detik antar set dan utamakan teknik terkontrol dibanding kecepatan.",
                    "Rest 60–90 seconds between sets and prioritize controlled form over speed.",
                ),
                "exercises": [
                    _ex(
                        "Bodyweight Squat", "Bodyweight Squat",
                        "3 set × 12–15 repetisi", "3 sets × 12–15 reps",
                        ["Berdiri dengan kaki selebar bahu, jari kaki sedikit mengarah keluar.", "Dorong pinggul ke belakang dan tekuk lutut seperti hendak duduk hingga paha sejajar lantai.", "Dorong tumit untuk kembali berdiri tegak sambil mengencangkan otot bokong."],
                        ["Stand shoulder-width apart with toes slightly turned out.", "Push hips back and bend knees until thighs are parallel to the floor.", "Drive through your heels to stand tall."],
                        "tutorial gerakan squat yang benar untuk pemula", "how to do bodyweight squat proper form",
                    ),
                    _ex(
                        "Incline Push-Up / Push-Up Lutut", "Incline / Knee Push-Up",
                        "3 set × 10–12 repetisi", "3 sets × 10–12 reps",
                        ["Letakkan tangan selebar bahu di tepi meja kokoh atau lantai (lutut menempel matras jika pemula).", "Jaga tubuh lurus dari kepala hingga pinggul, turunkan dada perlahan dengan siku 45° dari badan.", "Dorong kembali ke posisi awal sambil menghembuskan napas."],
                        ["Place hands shoulder-width on a sturdy bench or floor (knees down for beginners).", "Keep a straight body line and lower chest with elbows at ~45°.", "Press back up smoothly while exhaling."],
                        "tutorial incline push up pemula yang benar", "incline push up proper form tutorial",
                    ),
                    _ex(
                        "Glute Bridge", "Glute Bridge",
                        "3 set × 15 repetisi", "3 sets × 15 reps",
                        ["Berbaring telentang, tekuk lutut dengan telapak kaki menapak lantai selebar pinggul.", "Angkat pinggul ke atas hingga lutut, pinggul, dan bahu membentuk garis lurus.", "Tahan 1–2 detik di puncak sambil kencangkan bokong, lalu turunkan perlahan."],
                        ["Lie on your back with knees bent and feet hip-width apart.", "Lift hips until knees, hips, and shoulders form a straight line.", "Squeeze glutes for 1–2 seconds at the top, then lower slowly."],
                        "tutorial gerakan glute bridge yang benar", "glute bridge exercise proper form",
                    ),
                    _ex(
                        "Forearm Plank", "Forearm Plank",
                        "3 set × 30–45 detik", "3 sets × 30–45 seconds",
                        ["Tumpukan berat pada lengan bawah (siku tepat di bawah bahu) dan ujung jari kaki.", "Kencangkan perut dan bokong agar pinggul tidak turun atau terlalu naik.", "Bernapas teratur selama menahan posisi."],
                        ["Support yourself on forearms (elbows under shoulders) and toes.", "Brace your core and glutes so hips neither sag nor pike.", "Breathe steadily throughout the hold."],
                        "tutorial gerakan plank yang benar tanpa sakit pinggang", "how to do a forearm plank properly",
                    ),
                ],
            },
        ],
    },
    "gain": {
        "title": ("Peningkatan Massa Otot & Kekuatan", "Lean Muscle & Strength Gain"),
        "summary": (
            "Fokus pada latihan beban progresif (progressive overload) 3–4x/minggu dengan asupan protein optimal dan pemulihan cukup.",
            "Focus on progressive resistance training 3–4x/week with adequate protein and recovery.",
        ),
        "weekly_cardio_min": (60, 120),
        "strength_days": ("3–5 hari/minggu", "3–5 days/week"),
        "daily_steps": ("6.000–8.000 langkah/hari", "6,000–8,000 steps/day"),
        "sessions": [
            {
                "name": ("Latihan Tubuh Atas (Upper Body)", "Upper Body Hypertrophy"),
                "category": ("Hipertrofi & kekuatan", "Hypertrophy & strength"),
                "frequency": ("2x / minggu", "2x / week"),
                "duration_min": 50,
                "met": 5.5,
                "tip": (
                    "Naikkan beban atau tambah 1–2 repetisi secara bertahap tiap 1–2 minggu saat teknik sudah mantap.",
                    "Gradually increase load or add 1–2 reps every 1–2 weeks once form is solid.",
                ),
                "exercises": [
                    _ex(
                        "Dumbbell Bench Press / Floor Press", "Dumbbell Bench / Floor Press",
                        "4 set × 8–12 repetisi", "4 sets × 8–12 reps",
                        ["Berbaring di bangku datar atau matras sambil memegang sepasang dumbbell sejajar dada.", "Turunkan siku membentuk sudut sekitar 45° dari badan secara terkontrol.", "Dorong dumbbell lurus ke atas hingga lengan hampir lurus, lalu ulangi."],
                        ["Lie on a flat bench or floor holding dumbbells at chest level.", "Lower elbows at ~45° with control.", "Press dumbbells upward until arms are nearly extended."],
                        "tutorial dumbbell bench press yang benar", "dumbbell bench press proper form tutorial",
                    ),
                    _ex(
                        "One-Arm Dumbbell Row", "One-Arm Dumbbell Row",
                        "4 set × 10–12 repetisi / sisi", "4 sets × 10–12 reps / side",
                        ["Tumpu satu lutut dan tangan di bangku datar, punggung tetap lurus sejajar lantai.", "Tarik dumbbell ke arah pinggul (bukan bahu) dengan menggerakkan siku ke belakang.", "Turunkan perlahan hingga punggung terasa meregang penuh."],
                        ["Support one knee and hand on a bench with a flat back.", "Pull the dumbbell toward your hip by driving your elbow back.", "Lower with control for a full lat stretch."],
                        "tutorial dumbbell row punggung yang benar", "one arm dumbbell row proper form",
                    ),
                    _ex(
                        "Dumbbell Overhead Shoulder Press", "Dumbbell Overhead Press",
                        "3 set × 10–12 repetisi", "3 sets × 10–12 reps",
                        ["Duduk tegak atau berdiri dengan perut kencang, pegang dumbbell sejajar telinga.", "Dorong dumbbell ke atas kepala hingga lengan lurus tanpa melengkungkan punggung bawah.", "Turunkan kembali dengan tempo 2–3 detik."],
                        ["Sit tall or stand with braced core, holding dumbbells at ear level.", "Press overhead without arching your lower back.", "Lower smoothly in 2–3 seconds."],
                        "tutorial dumbbell shoulder press yang benar", "dumbbell shoulder press form tutorial",
                    ),
                ],
            },
            {
                "name": ("Latihan Tubuh Bawah (Lower Body)", "Lower Body Strength"),
                "category": ("Kaki & pinggul", "Legs & glutes"),
                "frequency": ("2x / minggu", "2x / week"),
                "duration_min": 50,
                "met": 5.8,
                "tip": (
                    "Lakukan pemanasan mobilitas pinggul dan pergelangan kaki 5 menit sebelum mengangkat beban.",
                    "Warm up hip and ankle mobility for 5 minutes before loaded sets.",
                ),
                "exercises": [
                    _ex(
                        "Goblet Squat", "Goblet Squat",
                        "4 set × 8–12 repetisi", "4 sets × 8–12 reps",
                        ["Pegang satu dumbbell vertikal di depan dada dengan kedua tangan.", "Turunkan pinggul di antara kedua lutut sambil menjaga dada tetap tegak.", "Dorong lantai lewat tengah telapak kaki untuk berdiri tegak."],
                        ["Hold a dumbbell vertically at your chest with both hands.", "Sit hips down between your knees while keeping chest upright.", "Drive through mid-foot to stand tall."],
                        "tutorial goblet squat yang benar", "goblet squat proper form tutorial",
                    ),
                    _ex(
                        "Romanian Deadlift (RDL) Dumbbell", "Dumbbell Romanian Deadlift (RDL)",
                        "4 set × 10–12 repetisi", "4 sets × 10–12 reps",
                        ["Berdiri selebar pinggul, lutut sedikit ditekuk (soft knees), dumbbell di depan paha.", "Dorong pinggul ke belakang sambil menurunkan dumbbell menyusuri paha hingga terasa tarikan di hamstring.", "Jaga punggung tetap rata, lalu dorong pinggul maju untuk berdiri tegak."],
                        ["Stand hip-width with soft knees, dumbbells in front of thighs.", "Hinge hips back keeping dumbbells close to legs until you feel a hamstring stretch.", "Keep spine neutral and drive hips forward to stand."],
                        "tutorial romanian deadlift dumbbell yang benar", "dumbbell romanian deadlift tutorial",
                    ),
                    _ex(
                        "Reverse Lunge", "Reverse Lunge",
                        "3 set × 10 repetisi / kaki", "3 sets × 10 reps / leg",
                        ["Langkahkan satu kaki ke belakang, turunkan lutut belakang mendekati lantai.", "Pastikan lutut depan sejajar dengan ujung jari kaki dan tubuh tegak.", "Dorong lewat tumit kaki depan untuk kembali ke posisi awal."],
                        ["Step one foot backward and lower the back knee toward the floor.", "Keep torso upright and front knee aligned over toes.", "Push through front heel to return to standing."],
                        "tutorial reverse lunge yang benar", "reverse lunge proper form tutorial",
                    ),
                ],
            },
        ],
    },
    "maintain": {
        "title": ("Pemeliharaan Berat Badan & Kebugaran Menyeluruh", "Weight Maintenance & Overall Fitness"),
        "summary": (
            "Seimbang mengikuti pedoman WHO: 150–300 menit kardio sedang/minggu ditambah latihan penguatan otot 2x/minggu.",
            "Balanced WHO approach: 150–300 min/week moderate aerobic activity plus twice-weekly muscle strengthening.",
        ),
        "weekly_cardio_min": (150, 210),
        "strength_days": ("2–3 hari/minggu", "2–3 days/week"),
        "daily_steps": ("7.500–9.000 langkah/hari", "7,500–9,000 steps/day"),
        "sessions": [
            {
                "name": ("Kardio Santai (Jogging / Bersepeda / Jalan Cepat)", "Steady Cardio (Jog / Cycle / Brisk Walk)"),
                "category": ("Kesehatan jantung", "Cardiovascular health"),
                "frequency": ("3–4x / minggu", "3–4x / week"),
                "duration_min": 35,
                "met": 5.5,
                "tip": (
                    "Pilih aktivitas yang menyenangkan agar mudah konsisten jangka panjang.",
                    "Pick an activity you enjoy so weekly consistency stays effortless.",
                ),
                "exercises": [
                    _ex(
                        "Jogging Santai / Lari Tempo Ringan", "Easy Conversational Jog",
                        "25–30 menit", "25–30 minutes",
                        ["Awali dengan jalan cepat 5 menit sebagai pemanasan.", "Lari dengan langkah ringan dan pendek, bahu rileks, mendarat di tengah telapak kaki.", "Akhiri dengan jalan santai 5 menit untuk menurunkan detak jantung."],
                        ["Warm up with a 5-minute brisk walk.", "Jog with short, light strides and relaxed shoulders.", "Cool down with 5 minutes of easy walking."],
                        "teknik lari jogging santai yang benar untuk pemula", "proper easy jogging form for beginners",
                    ),
                    _ex(
                        "Bersepeda Ritme Stabil", "Steady-State Cycling",
                        "30–40 menit", "30–40 minutes",
                        ["Atur tinggi sadel agar lutut sedikit menekuk saat pedal di titik terbawah.", "Kayuh dengan irama stabil (cadence nyaman) dan punggung tidak membungkuk berlebihan."],
                        ["Set saddle height so the knee stays slightly bent at the bottom of the stroke.", "Pedal at a smooth cadence with a neutral spine."],
                        "cara bersepeda yang benar agar lutut tidak sakit", "proper cycling posture beginner tutorial",
                    ),
                ],
            },
            {
                "name": ("Penguatan Otot & Inti (Core)", "Functional Strength & Core"),
                "category": ("Kebugaran fungsional", "Functional fitness"),
                "frequency": ("2x / minggu", "2x / week"),
                "duration_min": 35,
                "met": 4.8,
                "tip": (
                    "Latih seluruh kelompok otot utama agar postur, metabolisme, dan kepadatan tulang terjaga.",
                    "Train all major muscle groups to support posture, metabolism, and bone health.",
                ),
                "exercises": [
                    _ex(
                        "Bodyweight Squat", "Bodyweight Squat",
                        "3 set × 12 repetisi", "3 sets × 12 reps",
                        ["Kaki selebar bahu, turunkan pinggul ke belakang sambil menjaga dada tegak.", "Berdiri kembali dengan mendorong tumit."],
                        ["Feet shoulder-width, sit hips back with chest tall.", "Drive through heels to stand."],
                        "tutorial bodyweight squat yang benar", "bodyweight squat form guide",
                    ),
                    _ex(
                        "Dead Bug (Latihan Perut & Punggung Aman)", "Dead Bug Core Exercise",
                        "3 set × 10 repetisi / sisi", "3 sets × 10 reps / side",
                        ["Berbaring telentang, angkat lengan lurus ke atas dan tekuk lutut 90° di udara.", "Tempelkan punggung bawah ke matras, lalu luruskan lengan kanan dan kaki kiri bersamaan.", "Kembali ke tengah dan ganti sisi secara bergantian."],
                        ["Lie on your back with arms straight up and knees bent 90°.", "Press lower back gently into the mat, extend opposite arm and leg.", "Return to center and alternate sides."],
                        "tutorial gerakan dead bug untuk perut", "dead bug core exercise tutorial",
                    ),
                    _ex(
                        "Bird-Dog", "Bird-Dog",
                        "3 set × 10 repetisi / sisi", "3 sets × 10 reps / side",
                        ["Mulai dari posisi merangkak (tangan di bawah bahu, lutut di bawah pinggul).", "Luruskan lengan kanan ke depan dan kaki kiri ke belakang tanpa memiringkan pinggul.", "Tahan 2 detik, kembali perlahan, lalu ganti sisi."],
                        ["Start on all fours with hands under shoulders and knees under hips.", "Extend right arm forward and left leg back while keeping hips level.", "Hold 2 seconds, return smoothly, and switch sides."],
                        "tutorial gerakan bird dog punggung core", "bird dog exercise proper form",
                    ),
                ],
            },
        ],
    },
    "stamina": {
        "title": ("Peningkatan Stamina & Daya Tahan Kardio", "Stamina & Cardiovascular Endurance"),
        "summary": (
            "Tingkatkan kapasitas paru-paru dan jantung lewat perpaduan kardio zona 2 dan interval terukur.",
            "Build aerobic capacity and heart health through a mix of zone-2 endurance and structured intervals.",
        ),
        "weekly_cardio_min": (180, 260),
        "strength_days": ("2 hari/minggu", "2 days/week"),
        "daily_steps": ("9.000–12.000 langkah/hari", "9,000–12,000 steps/day"),
        "sessions": [
            {
                "name": ("Latihan Interval Jalan-Lari (Run-Walk / HIIT Ringan)", "Run-Walk Interval Training"),
                "category": ("Daya tahan & VO2 max", "Endurance & VO2 max"),
                "frequency": ("2x / minggu", "2x / week"),
                "duration_min": 30,
                "met": 7.0,
                "tip": (
                    "Beri jeda minimal 1 hari pemulihan antar sesi interval agar jantung dan otot beradaptasi optimal.",
                    "Leave at least 1 recovery day between interval sessions.",
                ),
                "exercises": [
                    _ex(
                        "Interval 1 Menit Lari / 2 Menit Jalan Cepat", "1 Min Jog / 2 Min Brisk Walk Intervals",
                        "8–10 putaran (24–30 menit)", "8–10 rounds (24–30 minutes)",
                        ["Lakukan pemanasan jalan santai 5 menit.", "Lari dengan tempo sedang selama 1 menit, lalu lanjut jalan cepat 2 menit untuk pemulihan napas.", "Ulangi 8–10 putaran sesuai kemampuan dan akhiri dengan pendinginan 5 menit."],
                        ["Warm up with 5 minutes of easy walking.", "Jog at a moderate pace for 1 minute, then brisk walk for 2 minutes.", "Repeat 8–10 rounds and cool down for 5 minutes."],
                        "tutorial latihan interval lari meningkatkan stamina", "run walk interval training stamina tutorial",
                    ),
                    _ex(
                        "Jumping Jack / Step Jack (Ramah Sendi)", "Jumping Jacks / Low-Impact Step Jacks",
                        "3 set × 45 detik", "3 sets × 45 seconds",
                        ["Berdiri tegak, lompat kecil membuka kaki sambil mengangkat kedua tangan ke atas kepala.", "Untuk versi rendah benturan, langkahkan satu kaki ke samping bergantian tanpa melompat.", "Jaga ritme napas tetap teratur."],
                        ["Stand tall, jump feet out while raising arms overhead.", "For low-impact, step one foot out at a time without jumping.", "Maintain steady breathing."],
                        "tutorial jumping jack yang benar", "jumping jacks and low impact step jacks tutorial",
                    ),
                ],
            },
            {
                "name": ("Lompat Tali / Kardio Ritmik", "Jump Rope / Rhythmic Cardio"),
                "category": ("Koordinasi & stamina", "Coordination & stamina"),
                "frequency": ("2x / minggu", "2x / week"),
                "duration_min": 25,
                "met": 8.0,
                "tip": (
                    "Gunakan alas sepatu yang empuk dan lompat cukup 2–3 cm dari lantai untuk mengurangi beban lutut.",
                    "Wear cushioned shoes and jump just 2–3 cm off the floor to minimize knee impact.",
                ),
                "exercises": [
                    _ex(
                        "Lompat Tali Dasar (Basic Bounce)", "Basic Jump Rope Bounce",
                        "5 set × 1–2 menit (istirahat 1 menit)", "5 sets × 1–2 min (1 min rest)",
                        ["Pegang gagang tali dengan siku dekat rusuk, putar tali menggunakan pergelangan tangan (bukan bahu).", "Lompat rendah dan mendarat lembut di bola telapak kaki dengan lutut sedikit rileks."],
                        ["Keep elbows close to ribs and turn the rope with your wrists.", "Jump low and land softly on the balls of your feet."],
                        "tutorial lompat tali skipping pemula yang benar", "jump rope tutorial for beginners proper form",
                    ),
                ],
            },
        ],
    },
    "flexibility": {
        "title": ("Fleksibilitas, Postur & Pemulihan Tubuh", "Flexibility, Posture & Mobility"),
        "summary": (
            "Cocok untuk mengurangi kaku akibat duduk lama di depan layar, memperbaiki postur, dan mempercepat pemulihan otot.",
            "Ideal for relieving desk stiffness, improving posture, and accelerating muscle recovery.",
        ),
        "weekly_cardio_min": (90, 150),
        "strength_days": ("1–2 hari/minggu", "1–2 days/week"),
        "daily_steps": ("6.000–8.000 langkah/hari", "6,000–8,000 steps/day"),
        "sessions": [
            {
                "name": ("Mobilitas Tulang Belakang & Bahu (Anti-Bungkuk)", "Spine & Shoulder Mobility Flow"),
                "category": ("Postur & peregangan", "Posture & mobility"),
                "frequency": ("4–6x / minggu", "4–6x / week"),
                "duration_min": 20,
                "met": 2.5,
                "tip": (
                    "Lakukan perlahan selaras napas—rasakan regangan nyaman, jangan dipaksa hingga nyeri tajam.",
                    "Move slowly with your breath—aim for a gentle stretch, never sharp pain.",
                ),
                "exercises": [
                    _ex(
                        "Cat-Cow Stretch", "Cat-Cow Stretch",
                        "2 set × 10–12 siklus napas", "2 sets × 10–12 breath cycles",
                        ["Posisi merangkak dengan tangan di bawah bahu dan lutut di bawah pinggul.", "Tarik napas sambil menurunkan perut dan mengangkat dada/pandangan (Cow).", "Hembuskan napas sambil melengkungkan punggung ke atas dan menundukkan kepala (Cat)."],
                        ["Start on all fours with hands under shoulders.", "Inhale, drop belly and lift chest (Cow).", "Exhale, round spine upward and tuck chin (Cat)."],
                        "tutorial gerakan cat cow stretch punggung", "cat cow stretch proper form tutorial",
                    ),
                    _ex(
                        "Child's Pose & Thoracic Opener", "Child's Pose & Thoracic Rotation",
                        "2 set × 45 detik", "2 sets × 45 seconds",
                        ["Duduk di atas tumit, julurkan kedua tangan jauh ke depan di atas matras hingga dahi rileks.", "Tarik napas dalam ke arah rusuk belakang untuk merilekskan punggung bawah dan bahu."],
                        ["Sit hips back toward heels and reach arms long on the mat.", "Breathe deeply into your upper back to release shoulder and lumbar tension."],
                        "tutorial childs pose peregangan punggung", "childs pose stretch tutorial",
                    ),
                    _ex(
                        "Hip Flexor Stretch (Peregangan Pinggul)", "Kneeling Hip Flexor Stretch",
                        "2 set × 30–45 detik / sisi", "2 sets × 30–45 sec / side",
                        ["Berlutut satu kaki di depan membentuk sudut 90° (letakkan bantal tipis di bawah lutut belakang jika perlu).", "Dorong pinggul perlahan ke depan sambil menjaga badan tegak hingga terasa regangan di pangkal paha belakang."],
                        ["Half-kneel with front knee at 90°.", "Gently shift hips forward while staying tall until you feel a stretch in the front of the back hip."],
                        "tutorial hip flexor stretch duduk lama", "kneeling hip flexor stretch tutorial",
                    ),
                ],
            },
        ],
    },
    "home": {
        "title": ("Olahraga di Rumah Tanpa Alat (Bodyweight)", "No-Equipment Home Workout"),
        "summary": (
            "Program praktis 25–30 menit di kamar atau ruang tamu tanpa dumbbell maupun keanggotaan gym.",
            "Practical 25–30 minute routines in your bedroom or living room with zero equipment.",
        ),
        "weekly_cardio_min": (120, 180),
        "strength_days": ("3–4 hari/minggu", "3–4 days/week"),
        "daily_steps": ("7.000–9.000 langkah/hari", "7,000–9,000 steps/day"),
        "sessions": [
            {
                "name": ("Sirkuit Bodyweight 25 Menit Tanpa Alat", "25-Min No-Equipment Bodyweight Circuit"),
                "category": ("Full body di rumah", "Home full-body"),
                "frequency": ("3–4x / minggu", "3–4x / week"),
                "duration_min": 25,
                "met": 5.2,
                "tip": (
                    "Lakukan tiap gerakan berurutan sebagai 1 sirkuit, istirahat 90 detik di akhir putaran, ulangi 3 putaran.",
                    "Perform exercises back-to-back as a circuit, rest 90 seconds after each round, repeat 3 rounds.",
                ),
                "exercises": [
                    _ex(
                        "Bodyweight Squat", "Bodyweight Squat",
                        "3 putaran × 15 repetisi", "3 rounds × 15 reps",
                        ["Berdiri selebar bahu, dorong pinggul ke belakang dan tekuk lutut terkontrol.", "Dorong tumit untuk berdiri tegak kembali."],
                        ["Stand shoulder-width, sit hips back with control.", "Push through heels to stand."],
                        "tutorial squat tanpa alat di rumah", "home bodyweight squat tutorial",
                    ),
                    _ex(
                        "Push-Up (Standar / Lutut / Dinding)", "Push-Up (Standard / Knee / Wall)",
                        "3 putaran × 10–12 repetisi", "3 rounds × 10–12 reps",
                        ["Pilih variasi yang sesuai kekuatanmu (dinding paling ringan, lutut sedang, penuh paling menantang).", "Turunkan dada dengan siku 45°, dorong kembali dengan perut tetap kencang."],
                        ["Pick the level that matches your strength (wall, knee, or full).", "Lower chest with elbows at 45° and press up with a braced core."],
                        "tutorial push up di rumah untuk pemula", "beginner home push up tutorial",
                    ),
                    _ex(
                        "Mountain Climber Tempo Terkontrol", "Controlled Mountain Climbers",
                        "3 putaran × 30 detik", "3 rounds × 30 seconds",
                        ["Mulai dari posisi high plank (tangan tepat di bawah bahu).", "Tarik lutut kanan ke arah dada lalu ganti lutut kiri secara bergantian sambil menjaga pinggul stabil."],
                        ["Start in a high plank with hands under shoulders.", "Drive knees alternately toward your chest while keeping hips steady."],
                        "tutorial gerakan mountain climber yang benar", "mountain climbers exercise proper form",
                    ),
                    _ex(
                        "Superman Hold (Penguatan Punggung)", "Superman Back Extension",
                        "3 putaran × 12 repetisi", "3 rounds × 12 reps",
                        ["Berbaring tengkurap di matras dengan lengan lurus ke depan.", "Angkat dada, lengan, dan kaki beberapa sentimeter dari lantai bersamaan, tahan 2 detik, lalu turunkan perlahan."],
                        ["Lie face down with arms extended forward.", "Lift chest, arms, and legs slightly off the mat, hold 2 seconds, lower slowly."],
                        "tutorial gerakan superman latihan punggung di rumah", "superman back exercise tutorial",
                    ),
                ],
            },
        ],
    },
}

GOAL_OPTIONS = [
    ("lose", "Menurunkan berat badan & bakar lemak", "Fat loss & muscle preservation"),
    ("gain", "Menaikkan massa otot & kekuatan", "Build muscle & strength"),
    ("maintain", "Menjaga berat badan & kebugaran", "Maintain weight & general fitness"),
    ("stamina", "Meningkatkan stamina & kardio", "Boost stamina & cardio"),
    ("flexibility", "Fleksibilitas, postur & peregangan", "Flexibility, posture & recovery"),
    ("home", "Olahraga di rumah tanpa alat", "No-equipment home workout"),
]


def recommend_workouts(profile: dict, language: str = "id", goal_override: str | None = None, query: str = "") -> dict:
    en = language == "en"
    idx = 1 if en else 0
    goal = goal_override if goal_override in GOAL_PLANS else profile["goal_type"]
    activity = profile["activity_level"]
    weight = float(profile["weight_kg"])
    height_m = float(profile["height_cm"]) / 100.0
    bmi = round(weight / (height_m * height_m), 1)
    age = age_of(profile["birth_date"], today())

    plan = GOAL_PLANS.get(goal, GOAL_PLANS["maintain"])
    dur_scale = 0.75 if activity == "sedentary" else (0.9 if activity == "light" else 1.0)
    q_norm = query.strip().lower()

    sessions = []
    for s in plan["sessions"]:
        dur = max(15, int(round((s["duration_min"] * dur_scale) / 5.0) * 5))
        kcal = int(round(s["met"] * weight * (dur / 60.0)))
        ex_list = []
        for ex in s["exercises"]:
            ex_name = ex["name"][idx]
            ex_steps = ex["tutorial"][idx]
            ex_search = ex["search"][idx]
            ex_obj = {
                "name": ex_name,
                "sets_reps": ex["sets_reps"][idx],
                "tutorial": ex_steps,
                **_links(ex_search),
            }
            if not q_norm or q_norm in ex_name.lower() or any(q_norm in st.lower() for st in ex_steps) or q_norm in s["name"][idx].lower():
                ex_list.append(ex_obj)
        if q_norm and not ex_list:
            continue
        session_search = f"tutorial {s['name'][idx]}" if not en else f"{s['name'][idx]} workout tutorial"
        sessions.append(
            {
                "name": s["name"][idx],
                "category": s["category"][idx],
                "frequency": s["frequency"][idx],
                "duration_min": dur,
                "estimated_kcal": kcal,
                "tip": s["tip"][idx],
                **_links(session_search),
                "exercises": ex_list,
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
        "profile_goal_type": profile["goal_type"],
        "goal_options": [{"key": k, "label": en_lbl if en else id_lbl} for k, id_lbl, en_lbl in GOAL_OPTIONS],
        "activity_level": activity,
        "bmi": bmi,
        "title": plan["title"][idx],
        "summary": plan["summary"][idx],
        "weekly_cardio_min": list(plan["weekly_cardio_min"]),
        "strength_days": plan["strength_days"][idx],
        "daily_steps": plan["daily_steps"][idx],
        "sessions": sessions,
        "safety_notes": notes,
        "reference": {
            "name": "WHO Guidelines on Physical Activity and Sedentary Behaviour (2020)",
            "url": "https://www.who.int/publications/i/item/9789240015128",
        },
    }
