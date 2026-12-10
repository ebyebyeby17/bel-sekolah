# Jika BelSekolah.exe diblokir antivirus

Aplikasi ini aman, tetapi belum punya **tanda tangan digital** (sertifikat berbayar). Windows dan antivirus
lebih curiga pada .exe baru yang belum ditandatangani dan belum banyak diunduh orang. Ini disebut
*false positive* (salah deteksi).

Yang sudah dilakukan di sisi pembuatan aplikasi:
- File tidak dipadatkan dengan UPX (pemadatan ini sering memicu antivirus).
- File punya ikon dan identitas lengkap (klik kanan > Properties > Details).
- Setiap rilis dibuat otomatis oleh GitHub dari kode sumber yang terbuka, dan disertai `SHA256SUMS.txt`
  untuk memastikan file tidak diubah orang lain.

## 1. Muncul layar biru "Windows protected your PC" (SmartScreen)
Klik **More info** (Info selengkapnya), lalu **Run anyway** (Tetap jalankan). Cukup sekali.

## 2. Pastikan file asli (opsional, 1 menit)
Buka PowerShell di folder file, ketik:

```powershell
Get-FileHash .\BelSekolah.exe -Algorithm SHA256
```

Hasilnya harus sama persis dengan baris `BelSekolah.exe` di file `SHA256SUMS.txt` pada halaman rilis.

## 3. Windows Defender menghapus / mengkarantina file
1. Buka **Windows Security** (Keamanan Windows) > **Virus & threat protection**.
2. Klik **Protection history** (Riwayat perlindungan), pilih item BelSekolah, klik **Actions > Restore**
   (Pulihkan) atau **Allow on device** (Izinkan di perangkat).
3. Agar tidak terulang, tambahkan pengecualian folder:
   **Virus & threat protection settings > Manage settings > Exclusions > Add or remove exclusions >
   Add an exclusion > Folder**, lalu pilih `C:\BelSekolah`.

Pengecualian hanya untuk folder aplikasi bel, jangan untuk seluruh drive.

## 4. Antivirus lain (Avast, AVG, Smadav, dll.)
Cari menu **Exceptions / Pengecualian / Whitelist**, lalu tambahkan folder `C:\BelSekolah`.

## 5. Laporkan salah deteksi ke Microsoft (membantu sekolah lain)
Buka <https://www.microsoft.com/wdsi/filesubmission>, pilih **Software developer** atau **Home customer**,
unggah `BelSekolah.exe`, pilih **Incorrect detection** (salah deteksi). Proses peninjauan bisa makan
beberapa hari sampai lebih dari seminggu.

## 6. Jika sering diblokir: pakai versi folder
`BelSekolah-Windows.zip` (versi folder) biasanya lebih jarang dicurigai daripada versi satu file.

## Solusi permanen (jangka panjang)
Tanda tangan digital (code signing). Pilihannya:
- **SignPath Foundation**: gratis untuk proyek open source, tetapi butuh lisensi open source (OSI),
  build otomatis, dan verifikasi dua langkah di GitHub. Penerbit yang tampil adalah "SignPath Foundation".
- **Sertifikat berbayar** dari penyedia sertifikat (biaya tahunan).
