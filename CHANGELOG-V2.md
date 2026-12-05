# MacroMate v2 — Daftar Optimasi & Fitur Baru

## 1. Optimasi Teknis (Railway, PostgreSQL & Mobile)
- **PostgreSQL Connection Pooling (`server/db.py`, `requirements.txt`)**: Menggunakan `psycopg_pool.ConnectionPool` (fallback otomatis ke `psycopg.connect`) serta dukungan jaringan internal Railway (`*.railway.internal`) dan indeks trigram `pg_trgm` untuk pencarian makanan lebih cepat.
- **Panggilan AI Asinkron & Auto-Fallback (`server/vision.py`, `server/chat.py`)**: Beralih ke `httpx.AsyncClient` non-blocking dengan fallback otomatis antar provider (`Groq` ↔ `Gemini` ↔ `Ollama`), fallback referensi lokal pada chatbot, serta perbaikan *syntax error* di `server/chat.py`.
- **Sinkronisasi Mobile Hemat Baterai (`mobile/App.js`)**: Penambahan `AppState` foreground sync, `pullToRefreshEnabled`, sinkronisasi Dark Mode ke `StatusBar`/`SafeAreaView`, serta pelengkapan modul `mobile/voice.js` dan `mobile/reminders.js`.

## 2. Fitur Baru
- **Mode Gelap (Dark Mode)**: Tombol toggle `☾` / `☀` di header (`web/index.html`, `web/style.css`, `web/app.js`), tersimpan di `localStorage`, otomatis mendeteksi preferensi sistem, dan sinkron ke aplikasi mobile.
- **Hapus & Pulihkan Katalog Makanan**: Endpoint `DELETE /api/v1/foods/{fid}`, `GET /api/v1/foods/hidden`, dan `POST /api/v1/foods/{fid}/restore`. Makanan pribadi dihapus permanen tanpa merusak riwayat jurnal lama (`food_id` di-set `NULL`), sedangkan makanan bawaan disembunyikan per akun dan bisa dipulihkan kapan saja.
- **Perluasan Katalog Sayuran & Lauk Indonesia (`db/foods.csv`)**: Ditambah 62 entri baru (total 134 item), mayoritas sayuran Indonesia (kangkung, brokoli, wortel, pakcoy, sawi, kembang kol, terong, labu siam, tauge, daun singkong, daun kelor, jamur, sayur asem, capcay, gado-gado, dll.).
- **Saran Aktivitas & Olahraga Personal (`server/workouts.py`, tab `#olahraga`)**: Endpoint `GET /api/v1/workouts/recommendations` menyesuaikan program latihan, durasi, estimasi kalori terbakar (MET), target langkah harian, dan catatan keamanan berdasarkan tujuan (`lose`/`maintain`/`gain`), aktivitas harian, BMI, dan usia.
- **Tanya Gizi Kontekstual (`server/chat.py`, `web/tanya-gizi.js`)**: Opsi *opt-in* menyertakan ringkasan sisa kalori, makro, dan air minum hari ini.
- **Scan Barcode Kemasan (`GET /api/v1/foods/barcode/{code}`)**: Integrasi Open Food Facts dengan cache lokal di database.
- **Pelacak Air Minum (`/api/v1/water`)**: Target hidrasi otomatis berdasarkan berat badan (`35 ml/kg`), tombol cepat `+250 ml` / `+500 ml`, dan undo.
- **Template Favorit & Catat Ulang 1 Klik (`/api/v1/templates`, `/api/v1/meals/{id}/duplicate`)**.
- **Ringkasan 7 Hari, Streak & Ekspor Laporan (`GET /api/v1/dashboard/weekly`, `GET /api/v1/reports/export?days=7`)**: Unduh CSV (UTF-8 BOM) atau Cetak / PDF langsung dari dashboard.

## 3. Keamanan Login (Email & Password Resmi)
- **Kebijakan Kata Sandi Kuat**: Minimal 10 karakter (huruf kapital, huruf kecil, angka, simbol), menolak kata sandi umum dan kata sandi yang mengandung bagian email.
- **Proteksi Brute-Force (`login_attempts`)**: Lockout otomatis 15 menit (HTTP 429 + `Retry-After`) setelah 5 kali gagal login per email & IP.
- **Anti-Enumerasi & Timing-Safe**: Verifikasi Argon2id dummy untuk email tidak terdaftar dan pesan error login generik.
- **Keamanan Refresh Token & Sesi**: `refresh_id` di-hash dengan SHA-256 di DB, deteksi *replay/reuse* otomatis mencabut semua sesi akun, ditambah fitur **Ganti Kata Sandi** (`POST /api/v1/auth/change-password`), **Pantau Sesi Aktif** (`GET /api/v1/auth/sessions`), dan **Keluar Semua Perangkat** (`POST /api/v1/auth/logout-all`).
- **HTTP Security Headers Middleware**: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, dan `Strict-Transport-Security` (saat hosted).

## Langkah Deploy ke Railway
1. Ekstrak ZIP ini ke repositori lokal Anda lalu commit & push ke GitHub.
2. Pastikan environment variable di Railway sudah terisi: `DATABASE_URL`, `JWT_SECRET` (min. 32 karakter acak), `RASA_HOSTED=1`, serta `GROQ_API_KEY` dan/atau `GEMINI_API_KEY` (opsional `S3_BUCKET` & kredensial R2/S3 untuk foto persisten).
3. Skema tabel baru dan 62 katalog sayuran/lauk akan otomatis dimigrasikan saat server FastAPI mulai.
