# MacroMate — jurnal gizi harian

MacroMate adalah MVP fase 1 dari blueprint pelacakan gizi. Website dan aplikasi mobile hibrida memakai satu server FastAPI. Kamu bisa membuat akun, menghitung target, mencatat makanan, memperbarui berat badan, dan memeriksa kembali hasil pengenalan foto sebelum menyimpannya.

Untuk memperbarui instalasi lokal sebelumnya, hentikan aplikasi lalu ekstrak isi folder MacroMate ke folder proyek yang sudah berisi data Anda. Jalankan kembali melalui peluncur baru.

## Mulai di laptop Windows

1. Ekstrak seluruh ZIP. Masuk ke folder yang berisi `Mulai-MacroMate.cmd`.
2. Pasang Python 3.12 beserta Python Launcher. Klik dua kali **Mulai-MacroMate.cmd**. Pada pemakaian pertama, peluncur membuat lingkungan Python dan mengunduh dependensi. Biarkan jendela terminal terbuka.
3. Buka **http://127.0.0.1:8000**. Pilih **Buat akun**, setujui keterangan penggunaan, lalu isi biometrik. Akun dan jurnal disimpan di laptop.
4. Untuk percobaan awal, pilih **Catat makan → Cari makanan → nasi putih**. Masukkan **150 gram**, lalu simpan. Ringkasan bertambah **270 kkal**. Jalur ini dapat digunakan sebelum memasang model foto.
5. Tekan Ctrl+C di terminal untuk berhenti. Menjalankan peluncur kembali memakai database yang sama.

Dokumentasi interaktif API ada di **http://127.0.0.1:8000/docs**. Untuk mencoba endpoint berakun, lakukan registrasi atau login, salin `access_token`, lalu masukkan melalui **Authorize**. Struktur OpenAPI tersedia di `/openapi.json`.

Untuk macOS/Linux, jalankan dari folder proyek dengan Python 3.12.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn server.main:app --port 8000
```

## Urutan implementasi

| Tahap | Lokasi | Isi |
| --- | --- | --- |
| 1. Database | `db/schema.sql`, `db/foods.csv` | Enam tabel inti, tabel sesi dan kuota, indeks, foreign key, serta data gizi per 100 g bagian yang dapat dimakan. |
| 2. Backend | `server/nutrition.py`, `auth.py`, `vision.py` | Perhitungan terpusat, Argon2id, JWT akses dan refresh berotasi, integrasi Ollama, privasi foto dan kuota scan. |
| 3. REST API | `server/main.py`, `models.py` | Validasi, hak akses per akun, transaksi draf/konfirmasi, pencarian katalog, dashboard dan jurnal ilmiah. |
| 4. Website | `web/` | Antarmuka HTML/CSS/JavaScript berbahasa Indonesia. Aset dilayani langsung oleh FastAPI. |
| 5. Mobile | `mobile/` | Aplikasi Expo/React Native dengan WebView untuk jurnal bersama, kamera/galeri native serta kompresi JPEG. |

### Hubungan database

- Satu akun memiliki banyak riwayat biometrik. Setiap pembaruan menghasilkan satu snapshot target dan tautan DOI. Satu target aktif berlaku per akun.
- Satu catatan makan menyimpan banyak komponen dengan berat dan nilai gizi saat dicatat. Porsi baru dihitung di server dari nilai per 100 gram.
- Makanan bawaan dapat dipakai semua akun. Makanan pribadi dan catatan hanya tersedia untuk pemiliknya.
- Dashboard hanya menjumlahkan catatan berstatus `confirmed`. Draf foto yang belum selesai bisa dibuka lagi dari tanggal jurnalnya. Pembaruan target hari ini tidak mengubah target tanggal sebelumnya.
- Hari jurnal dan kuota menggunakan WIB. SQLite membuat `data/rasa.db` secara otomatis. PostgreSQL diaktifkan melalui `DATABASE_URL`. Cadangkan database serta foto dan simpan kunci JWT secara privat.

## Mengaktifkan pemindaian foto

Pasang Ollama di komputer yang menjalankan backend. Jalankan layanan Ollama, kemudian unduh model satu kali.

```sh
ollama pull qwen2.5vl:7b
ollama list
```

Jika layanan Ollama belum aktif, jalankan `ollama serve` di terminal terpisah. Backend memakai `http://127.0.0.1:11434` dan model `qwen2.5vl:7b` secara bawaan. Buka **Catat makan → Pindai foto**. Klien memampatkan gambar hingga sisi terpanjang 800 piksel, kemudian server membersihkan metadata dan meminta daftar komponen dari model.

Qwen2.5-VL 7B varian Ollama Q4_K_M berlisensi Apache 2.0 dengan berkas model sekitar 6 GB. Ukuran unduh berbeda dari kebutuhan RAM/VRAM saat inferensi. Pemilihan model mempertimbangkan keluaran terstruktur, masukan gambar, dan penggunaan lokal tanpa tarif per pemindaian. Kecepatan dan akurasi pengenalan hidangan Indonesia perlu diukur di perangkat tujuan. Energi listrik dan perangkat ditanggung pengguna. Untuk perangkat yang kesulitan memuat 7B, varian 3B merupakan opsi yang dapat diuji tersendiri. Unduh `qwen2.5vl:3b`, atur `OLLAMA_MODEL` pada proses backend, lalu mulai ulang. Lisensi tiap varian mengikuti halaman modelnya.

Saat nama makanan cocok, aplikasi memakai TKPI/USDA. Kandidat lain diberi label **Estimasi AI**. Pengguna dapat menghapus bahan, mencari pengganti, mengubah gram, dan menyertakan minyak atau santan yang ditawarkan model. Satuan rumah tangga di layar merupakan perkiraan konversi. Pilih gram untuk memakai hasil timbangan. Jika layanan model belum siap, aplikasi memberi pesan dan pilihan manual tetap tersedia. Batas bawaan adalah 10 scan berhasil per akun per hari.

Rujukan model tersedia di [Ollama](https://ollama.com/library/qwen2.5vl:7b).

## Data gizi dan aturan target

Katalog awal berisi **24 entri**, terdiri dari 20 entri TKPI dan 4 entri USDA. Kolom `source_ref` menyimpan kode TKPI atau FDC ID. Contohnya, nasi putih TKPI AP001 menyediakan 180 kkal, 39,8 g karbohidrat, 3 g protein, dan 0,3 g lemak per 100 g. Telur, pisang, dan dada ayam memakai entri USDA dengan bentuk olahan yang disebutkan di katalog.

Untuk memperluas katalog, tambahkan baris berkode baru dengan format yang sama pada `db/foods.csv` lalu mulai ulang. Untuk USDA, unduh dan ekstrak berkas **SR Legacy JSON** dari FoodData Central, kemudian jalankan dari root proyek. Importir mengambil energi dalam kkal dan tiga makronutrien dalam gram. Baris dengan nilai yang tidak lengkap dilewati. Nama baru dari USDA menggunakan bahasa sumbernya.

```sh
python -m db.import_usda "lokasi/berkas-SR-Legacy.json"
```

Sumber resmi tersedia di [TKPI 2017, Kementerian Kesehatan](https://repository.kemkes.go.id/book/777) dan [USDA FoodData Central](https://fdc.nal.usda.gov/download-datasets/).

Backend menerapkan Mifflin–St Jeor, lalu mengalikan estimasi energi istirahat dengan faktor aktivitas dari PRD. Mode umum memakai distribusi 50% karbohidrat, 20% protein, dan 30% lemak. Mode aktif memakai 1,8 g protein/kg dan 25% energi dari lemak, dengan sisa energi untuk karbohidrat. Besar penyesuaian tujuan adalah 15% TDEE yang dibatasi 300–500 kkal. Angka ini adalah aturan produk. Rujukan formula dan makro disimpan per snapshot.

Sasaran penggunaan adalah dewasa sehat usia 18–60 tahun. Onboarding mewajibkan persetujuan. Profil di luar rentang usia, target di bawah 1.200 kkal, atau permintaan defisit pada profil dengan BMI di bawah 18,5 dialihkan dari perhitungan otomatis. Batas aplikasi ini tidak menentukan kelayakan klinis seorang individu. Halaman **Dasar ilmiah** memuat tujuh DOI dari PRD.

## PostgreSQL melalui Docker

Pasang Docker dengan Compose v2. Jalankan dari root proyek.

```sh
python init_env.py
docker compose up -d --build
```

Perintah pertama menghasilkan kata sandi database dan kunci JWT acak untuk proyek ini. Jika ingin mengaktifkan Ollama di dalam Compose, gunakan profil berikut.

```sh
docker compose --profile vision up -d
docker compose exec ollama ollama pull qwen2.5vl:7b
```

Buka alamat web yang sama. PostgreSQL menyimpan data dalam volume `pgdata`, sedangkan foto tersimpan di `appdata`. Untuk menghentikan layanan gunakan `docker compose --profile vision down`. Mode Compose memiliki database terpisah dari mode SQLite.

Foto disimpan privat di `data/photos` secara bawaan. Untuk MinIO/R2, siapkan bucket privat, pasang `boto3` jika menjalankan Python langsung, lalu berikan `S3_BUCKET`, `S3_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, dan bila diperlukan `AWS_DEFAULT_REGION` kepada proses backend. Dalam Docker, tambahkan variabel tersebut pada environment layanan `api`. Foto diteruskan ke alamat Ollama yang dikonfigurasi operator. Gunakan HTTPS untuk layanan di luar laptop atau Wi-Fi uji.

## Menjalankan aplikasi mobile

Aplikasi mobile adalah klien hibrida dengan komponen kamera dan galeri native. Formulir, jurnal, dan layar koreksi dimuat dari alamat server MacroMate. Karena itu server harus berjalan dan dapat dijangkau ponsel. Akun pengguna yang sama mengakses catatan yang sama di kedua perangkat. Dashboard memuat ulang saat kembali aktif dan memeriksa perubahan setiap 15 detik selama tidak ada formulir terbuka.

1. Untuk pengembangan di Wi-Fi pribadi, jalankan backend dari lingkungan Python proyek dengan `python -m uvicorn server.main:app --host 0.0.0.0 --port 8000`.
2. Di Windows, lihat IPv4 Wi-Fi dengan `ipconfig`. Buka alamat seperti `http://192.168.1.12:8000` dari browser HP. Ganti alamat contoh dengan IPv4 laptopmu. Firewall Windows mungkin meminta izin jaringan privat. Untuk build rilis gunakan origin **HTTPS** yang dapat diakses perangkat.
3. Masuk ke folder `mobile`. Buat file `.env` berisi `EXPO_PUBLIC_SERVER_URL=http://192.168.1.12:8000` untuk pengembangan. Jika melakukan build lokal Android/iOS untuk uji HTTP, tetapkan juga `RASA_LOCAL_HTTP=1` di environment saat prebuild. Pada rilis, isi URL dengan HTTPS dan hapus pengaturan HTTP lokal.
4. Dengan Node.js 22 LTS dan toolchain Expo SDK 54, jalankan perintah berikut.

```sh
npm install
npx expo install --check
npx expo start
```

Untuk Expo Go, gunakan versi yang mendukung SDK 54. Alternatifnya pakai development build lokal. Dengan Android Studio, Android SDK, dan perangkat/emulator siap, jalankan `npx expo run:android`. Untuk iOS gunakan macOS dengan Xcode dan jalankan `npx expo run:ios`. Alamat laptop untuk emulator Android bawaan biasanya `http://10.0.2.2:8000`. Instalasi pertama memerlukan internet untuk mengunduh dependensi.

## Pengujian

```sh
python -m unittest discover -s tests -v
```

Pengujian menggunakan database sementara dan respons model terkontrol. Cakupannya mencakup registrasi, JWT dan refresh, validasi usia, kalkulasi target, makanan pribadi, isolasi antar-akun, pembatalan transaksi parsial, kuota, draf foto, koreksi gram, konfirmasi ulang, serta penanganan model offline. Untuk mengukur kemampuan model, siapkan contoh foto dengan nama bahan dan berat timbangan, lalu bandingkan draf sebelum koreksi dengan data tersebut. KPI akurasi atau latensi model belum diukur.

Rilis ini memuat source web dan mobile beserta backend. Pengujian saat pembuatan memakai SQLite. Build APK/IPA, pengujian PostgreSQL/MinIO pada layanan nyata, dan inferensi Qwen dengan bobot asli masih perlu dijalankan di perangkat tujuan. Pemindaian barcode, ekspor laporan, dan integrasi Health Connect/Apple Health berada di fase kedua PRD.

Pengujian browser juga mencakup alur registrasi hingga jurnal pada viewport desktop 1330 × 860 dan ponsel 390 × 844, kompresi gambar dari 1024 × 900 menjadi 800 × 703, serta koreksi foto memakai layanan uji yang mengikuti kontrak Ollama. Pada skenario terakhir, total 390 kkal tetap sama ketika draf dibuat dan naik ke 570 kkal setelah konfirmasi 100 g nasi. Skenario ini memeriksa alur integrasi.

## Katalog makanan dan serat

Hasil pencarian memuat energi, karbohidrat, protein, lemak, dan serat per 100 g
bagian yang dapat dimakan. Isi catatan dan rincian jurnal menampilkan angka
sesuai berat porsi. Serat yang kosong pada sumber atau label ditampilkan sebagai
“Serat belum tersedia”. Nilai 0 g berarti sumber melaporkan nol. Untuk ayam,
gunakan bagian yang dimakan dan pilih entri mentah atau matang sesuai saat ditimbang.

Sumber katalog adalah TKPI Kemenkes 2017 (kode pangan pada kolom source_ref)
dan USDA FoodData Central, SR Legacy April 2018 (FDC ID pada kolom source_ref,
serat total nutrien 1079). Tautan dan studi pendukung mengenai variasi oat
tersedia di halaman Dasar ilmiah.

Untuk memperbarui instalasi Windows yang sudah berjalan, hentikan server,
cadangkan folder data, lalu salin isi folder MacroMate dari ZIP ke folder
aplikasi lama yang berisi Mulai-MacroMate.cmd. Jalankan kembali file .cmd.
Katalog bawaan dimuat dan database dimigrasikan saat aplikasi mulai.
