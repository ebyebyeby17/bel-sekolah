# Bel Sekolah Otomatis (Windows)

Aplikasi bel sekolah layar penuh yang ringan, berjalan otomatis saat Windows menyala,
dan menyimpan semua data di komputer sendiri (tetap jalan tanpa internet).

---

## A. Cara memakai (untuk pengguna awam)

### Cara 0: Unduh langsung (paling mudah)
Buka halaman Releases di GitHub, unduh **BelSekolah.exe** (satu file), taruh di folder sendiri
(misalnya `C:\BelSekolah\BelSekolah.exe`), lalu klik dua kali. Folder `data` (jadwal, suara, logo)
otomatis dibuat di sampingnya. Jika diblokir antivirus, baca `docs/ANTIVIRUS.md`.

### Cara 1: Buat sendiri file .exe
1. Di komputer mana saja yang punya Python (lihat Cara 2 langkah 1), klik dua kali **`build_exe.bat`**.
   Tunggu sampai muncul tulisan *Selesai*.
2. Hasilnya **`dist\BelSekolah.exe`**. Taruh di folder sendiri, misalnya `C:\BelSekolah`.
   *(Jangan taruh di `C:\Program Files`, supaya data bisa disimpan di folder yang sama.)*
3. Klik dua kali **`BelSekolah.exe`**. Selesai, komputer bel **tidak perlu** Python.

### Cara 2: Jalankan langsung dari kode
1. Pasang Python 3.10 atau lebih baru dari <https://www.python.org/downloads/windows/>.
   Saat memasang, **centang "Add python.exe to PATH"**. (Tkinter sudah ikut terpasang.)
2. Klik dua kali **`jalankan.bat`**.
3. Jika ada masalah, klik **`jalankan_debug.bat`** untuk melihat pesan kesalahan.

### Langkah pertama setelah aplikasi terbuka
1. Ketuk ikon **≡** (pojok kiri atas).
2. Tab **⑤ Tampilan** → isi nama sekolah, pilih logo, pilih tema → *Simpan & terapkan*.
3. Tab **② Audio** → *Tambah file…* untuk memasukkan MP3/WAV bel Anda (3 suara contoh sudah tersedia).
4. Tab **① Jadwal & Event** → ubah bel contoh di *Jadwal Reguler*, atau tambah bel baru.
   Gunakan **▶ Tes bunyi** untuk mencoba.
5. Tab **④ Sistem & Keamanan** → centang *Jalankan otomatis saat login Windows*, atur **PIN** → *Simpan*.
6. Tab **③ Auto ON/OFF** → atur jam mati/sleep otomatis dan jadwal bangun (baca penjelasan di layar).

### Memindahkan jadwal ke komputer lain (Excel)
1. Di komputer 1: Pengaturan > Jadwal & Event > **Ekspor ke Excel**. Terbentuk file Excel dan folder
   "... - suara" di sampingnya.
2. Ubah isinya di Excel bila perlu (ada lembar Petunjuk dan pilihan dropdown).
3. Salin file Excel **dan** folder suaranya ke komputer 2.
4. Di komputer 2: Pengaturan > Jadwal & Event > **Impor dari Excel**. Jika ada isian salah, aplikasi
   menunjukkan nomor barisnya dan tidak mengubah apa pun. Jadwal lama dicadangkan di `data\cadangan`.

### Lupa PIN
Klik dua kali **`reset_pin.bat`** di folder aplikasi. PIN terhapus, jadwal tetap aman.

### Pintasan
| Tombol | Fungsi |
|---|---|
| Ketuk **≡** atau `Ctrl+Shift+S` | Buka pengaturan (minta PIN bila aktif) |
| `F11` | Keluar/masuk layar penuh (minta PIN bila aktif) |
| `Tab` lalu `Enter` | Pilih dan tekan tombol di layar jam (menu, ganti terang/gelap, hentikan bel) |
| **■ HENTIKAN BEL** (muncul saat bel berbunyi) | Hentikan bel darurat (tanpa PIN) |

---

## B. Arsitektur & pilihan teknologi

**Python 3 + Tkinter + SQLite + Windows API (ctypes).** Semuanya bawaan Python, tidak ada pustaka
wajib yang perlu diunduh.

| Kebutuhan | Solusi | Alasan |
|---|---|---|
| Ringan | Tkinter (bawaan) | ±30–50 MB RAM, CPU ≈0% saat diam. Electron ±200–400 MB. |
| Putar MP3 & WAV | MCI `winmm.dll` (bawaan Windows) | Tanpa codec/pustaka tambahan. |
| Auto-unmute & volume | Core Audio API via ctypes | Tanpa `pycaw`/`comtypes`. |
| Penyimpanan offline | SQLite (1 file `data\belsekolah.db`) | Tahan crash (mode WAL), mudah dicadangkan. |
| Auto-start, shutdown, wake | Registry `Run`, `shutdown.exe`, `SetSuspendState`, `schtasks` | Fitur resmi Windows. |
| Distribusi | PyInstaller → `BelSekolah.exe` | Komputer bel tidak perlu Python. |

Alternatif yang juga baik: **C# .NET (WinForms/WPF)**: sedikit lebih "native", tetapi butuh Visual Studio
untuk dikembangkan. Python dipilih agar mudah dibaca, diubah, dan dikembangkan bertahap.

```
 ┌──────────────── Thread UI (Tkinter) ────────────────┐
 │  MainScreen (jam, status)   SettingsWindow (7 tab)  │
 └────────▲──────────────────────────▲─────────────────┘
          │ baca status              │ simpan jadwal
          │                          ▼
 ┌────────┴────────┐  play()  ┌──────────────┐     ┌──────────────┐
 │ SchedulerEngine │ ───────► │  BellPlayer  │ ──► │ MCI + Volume │
 │ (thread, 1 dtk) │          │ (thread)     │     │ (Windows)    │
 └────────┬────────┘          └──────────────┘     └──────────────┘
          │ baca/tulis                  ▲
          ▼                             │ ui_queue ("power")
 ┌───────────────────┐       ┌──────────┴───────────┐
 │ SQLite (data/)    │       │ Hitung mundur 30 dtk │
 └───────────────────┘       │ → shutdown / sleep   │
                             └──────────────────────┘
```

Tiga thread terpisah: tampilan yang macet **tidak** menghentikan bel, dan bel yang sedang berbunyi
tidak membuat jam tersendat. *Watchdog* tiap 10 detik menghidupkan ulang thread yang mati.

---

## C. Struktur folder

```
BelSekolah/
├─ main.py                 Titik masuk (--reset-pin tersedia)
├─ app/
│  ├─ config.py            Lokasi data, versi, pengaturan bawaan
│  ├─ db.py                Skema SQLite + fungsi simpan/baca + data contoh
│  ├─ scheduler.py         Mesin penjadwal + aturan prioritas + validasi bentrok
│  ├─ audio.py             Pemutar bel (1x / ulang N kali / ulang M menit)
│  ├─ volume.py            Auto-unmute & volume master Windows
│  ├─ winsys.py            Auto-start, satu instance, shutdown, wake timer
│  ├─ security.py          Hash PIN (PBKDF2)
│  ├─ main_app.py          Merakit semua bagian
│  └─ ui/
│     ├─ main_screen.py    Layar penuh: mengumpulkan data, mouse & keyboard
│     ├─ layout.py         Komposisi layar (grid 1500x1080, diskalakan proporsional)
│     ├─ graphics.py       Bentuk halus, ikon, kartu flip + animasinya
│     ├─ render.py         Penggambar ke kanvas Tk dan ke gambar (pratinjau)
│     ├─ fonts.py          Memuat huruf Barlow
│     ├─ settings.py       Jendela pengaturan: menu samping + halaman
│     ├─ pages.py          Isi 7 halaman pengaturan
│     ├─ forms.py          Formulir bel, event, Auto-OFF, pratinjau jadwal
│     ├─ kit.py            Komponen modern: sakelar, segmen, pemilih jam/tanggal, chip hari, dll.
│     ├─ widgets.py        Papan PIN dan hitung mundur Auto-OFF
│     └─ theme.py          Palet terang/gelap + cek kontras WCAG
├─ assets/sounds/          Suara bel contoh (disalin ke data/ saat pertama jalan)
├─ assets/fonts/           Huruf Barlow (lisensi OFL, lihat OFL.txt)
├─ assets/logo_default.png Logo bawaan SMP Negeri 8 Jakarta
├─ tools/preview.py        Membuat gambar pratinjau layar jam tanpa Windows
├─ data/                   DIBUAT OTOMATIS: database, audio, logo, log
├─ app/transfer.py        Ekspor & impor jadwal lewat Excel
├─ tests/                  Tes otomatis: jadwal, kontras warna, ekspor-impor Excel
├─ docs/AUTO-ON.md         Panduan menyalakan PC otomatis
└─ *.bat                   jalankan, debug, build exe, reset PIN, tes
```

**Cadangan data:** cukup salin folder `data\` (berisi database, audio, logo).

---

## D. Skema data (SQLite)

| Tabel | Isi penting |
|---|---|
| `profiles` | `kind` (`regular`/`event`), `start_date`–`end_date`, `start_time`–`end_time` (opsional), `mode` (`override`/`merge`), `priority`, `enabled` |
| `bells` | `profile_id`, `name`, `time` (HH:MM), `days` (7 karakter Sen..Min, mis. `1111100`), `audio_id`, `play_mode` (`once`/`count`/`duration`), `repeat_count`, `gap_sec`, `duration_min`, `volume` |
| `audio` | `name` (tampilan), `filename` (di `data\sounds`) |
| `power_tasks` | `action` (`shutdown`/`restart`/`sleep`/`hibernate`), `time`, `days`, `countdown_sec` |
| `history` | `ts`, `fire_key` (unik), `bell_name`, `profile_name`, `play_mode`, `status`, `detail` |
| `settings` | pasangan kunci–nilai (JSON) |
| `meta` | `last_check` (waktu cek terakhir penjadwal), `schema_version` |

## E. Aturan prioritas jadwal

1. Dasarnya adalah **satu profil Reguler aktif** (bisa ada beberapa, mis. *Reguler* dan *Ujian*; pilih
   dengan ★).
2. **Event** berlaku otomatis bila tanggal hari ini ada di rentangnya. Event diproses dari prioritas
   terkecil ke terbesar:
   - **override (Ganti):** bel yang sudah ada **di dalam rentang jam event** dihapus, lalu bel event dipakai.
     Di luar rentang jam itu, bel reguler tetap berbunyi.
   - **merge (Tambah):** bel event ditambahkan, bel reguler tetap.
3. Jika dua bel jatuh di **menit yang sama**, bel dari prioritas lebih tinggi yang menang.
4. Layar utama menampilkan profil yang sedang berkuasa (mis. "● Event: Ujian Semester").
5. Tab Jadwal otomatis memperingatkan: bentrok jam, bel tanpa audio, bel event di luar rentang jam,
   event tumpang tindih dengan prioritas sama, dan event yang sudah lewat.
   Tombol **Pratinjau jadwal per tanggal** menunjukkan hasil akhir untuk tanggal mana pun.

## F. Logika mesin penjadwal (anti-terlewat)

Setiap ±1 detik, penjadwal memeriksa **jendela waktu** `(cek_terakhir, sekarang]`, bukan "apakah
sekarang tepat 07:00:00":

| Situasi | Perilaku |
|---|---|
| Thread tertunda beberapa detik (lag) | Bel tetap tertangkap karena masuk jendela. |
| PC bangun dari sleep, bel terlambat ≤ toleransi (default 60 dtk) | Bel paling baru dibunyikan. |
| Terlambat lebih dari toleransi | Tidak dibunyikan, dicatat **terlewati** di Riwayat. |
| Aplikasi restart / listrik padam | `last_check` disimpan ke DB tiap 15 dtk → bel yang terlewat tetap tercatat. |
| Jam Windows dimundurkan | Jendela diatur ulang, bel tidak berbunyi dua kali. |
| Mencegah dobel | Setiap jadwal punya kunci unik `tanggal|id_bel|jam` di tabel `history`. |
| Dua aplikasi terbuka | Dicegah dengan *mutex* Windows (hanya satu instance). |

Opsi *Cegah PC & monitor tidur* (aktif bawaan) memakai `SetThreadExecutionState` agar Windows tidak
sleep sendiri selama jam sekolah.

## G. Mode putar bel
- **1x**: sekali putar penuh.
- **Ulang N kali**: diputar N kali dengan jeda (detik) yang bisa diatur.
- **Ulang M menit**: diulang terus dengan jeda, berhenti tepat saat M menit tercapai.

Bel baru selalu menggantikan bel yang sedang berbunyi. Saat bel mulai, volume Windows dinaikkan ke
batas minimal dan mute dimatikan, lalu dikembalikan setelah selesai (bisa diatur).

---

## G2. Desain layar jam

- **Gaya:** kartu jam flip (angka di kartu dengan garis engsel), dibaca jelas dari ujung ruangan.
- **Warna:** "Indigo" diambil dari logo sekolah. Merah hanya muncul saat bel berbunyi.
  Ada 5 warna identitas (Indigo, Hijau, Biru, Marun, Netral), masing-masing versi terang & gelap.
  Semua pasangan teks lolos kontras WCAG AA (diuji di `tests/test_theme.py`).
- **Mode:** Terang, Gelap, atau Ikuti Windows. Tombol matahari/bulan di pojok kanan atas.
- **Huruf:** Barlow, grotesk bergaya rambu yang angkanya tegas dari jauh. Dibundel sehingga sama di semua PC.
- **Proporsional:** semua ukuran dihitung dari grid 1500x1080, jadi rapi di 1920x1080, 1366x768, maupun 1024x768.
- **Animasi:** kartu terlipat saat angka berganti (0,4 detik). Mati otomatis bila "Show animations"
  di Windows dimatikan, atau lewat tab Tampilan.

## G3. Jendela pengaturan

- Menu di samping kiri (Jadwal & Event, Audio, Auto ON/OFF, Sistem & Keamanan, Tampilan, Riwayat, Keluar).
- Pengaturan langsung tersimpan begitu diubah, ditandai "Tersimpan". Formulir data baru memakai Simpan/Batal.
- Jam diisi dengan mengetik, roda mouse, tombol panah keyboard, atau panel pilih jam lalu menit.
- Tanggal dipilih dari kalender. Hari dipilih dengan chip Sen sampai Min.
- Mengikuti mode terang/gelap layar jam. Semua bisa dipakai dengan keyboard (Tab, Enter, Spasi, panah).
- Setiap build di GitHub menjalankan aplikasi di Windows, memotret semua halaman, dan menguji fungsi
  (tambah bel, event, Auto-OFF, sakelar, nama sekolah). Hasilnya: `Tangkapan-Layar.zip` di Releases.

## H. Untuk pengembang

```bat
python -m unittest discover -s tests -v   :: atau klik tes.bat
```
Wajib untuk menjalankan dari kode: `pip install pillow` (sudah ikut di dalam .exe).
Pratinjau layar jam: `python tools/preview.py` (hasil di folder `preview/`).

**Tahap pengembangan berikutnya (saran):**
1. Bel manual cepat di layar utama (tombol "Bunyikan sekarang").
2. Ekspor/impor jadwal ke file JSON untuk dipindah antar-sekolah.
3. Pengumuman suara (Text-to-Speech) sebelum bel.
4. Sinkronisasi waktu otomatis (`w32tm /resync`) saat aplikasi mulai.

## I. Pemecahan masalah
| Gejala | Coba |
|---|---|
| Bel tidak berbunyi | Tab ⑥ → lihat status di Riwayat & Diagnostik; uji dengan ▶ Tes. Pastikan speaker menyala. |
| MP3 tertentu gagal | Konversi ke WAV atau MP3 standar (44,1 kHz). |
| Aplikasi tidak muncul saat Windows menyala | Tab ④ centang auto-start → Simpan. Atur login otomatis Windows (`netplwiz`). |
| Jadwal bangun gagal dibuat | Jalankan aplikasi sebagai Administrator sekali, atau buat manual (docs/AUTO-ON.md). |
| Jam di layar salah | Perbaiki jam & zona waktu Windows (Settings → Time & language). |
