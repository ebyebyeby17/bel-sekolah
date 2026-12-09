# Panduan Auto-ON (menyalakan PC otomatis)

## Kenapa aplikasi tidak bisa menyalakan PC sendiri?
Saat PC **Shut down** (status S5), semua program berhenti, termasuk aplikasi ini. Yang masih "hidup"
hanya jam kecil di motherboard (RTC) dan kartu jaringan. Karena itu, menyalakan PC harus dibantu
oleh **Windows (dari Sleep/Hibernate)** atau oleh **BIOS/UEFI (dari mati total)**.

| Cara | Dari kondisi | Tingkat kesulitan | Keterangan |
|---|---|---|---|
| A. Sleep + Wake Timer | Sleep (S3) / Hibernate (S4) | Mudah, dari aplikasi | Listrik harus tetap tersambung |
| B. BIOS RTC Alarm | Mati total (S5) | Sedang, diatur di BIOS | Tidak semua motherboard/laptop punya |
| C. BIOS "Power On after AC loss" + timer stopkontak | Listrik mati | Sedang | Butuh timer listrik |
| D. Wake-on-LAN | Mati/Sleep | Sulit | Butuh PC/HP lain di jaringan yang sama |

---

## A. Sleep + Wake Timer (disarankan)
1. Buka aplikasi → **≡** → tab **③ Auto ON/OFF**.
2. Bagian **Auto-OFF** → *+ Tambah* → Aksi **Tidur (Sleep)**, misalnya jam 15:30, Sen–Sab.
3. Bagian **Auto-ON** → isi jam bangun, misalnya 06:30, centang hari → **Buat / perbarui jadwal bangun**.
4. Klik **Izinkan wake timer (power plan)**.
5. Klik **Cek status** → pastikan tugas `BelSekolah\BangunkanPC` muncul.
6. Uji: atur jam bangun 3 menit dari sekarang, tidurkan PC (Start → Power → Sleep), tunggu.

Jika langkah 3 gagal, buat manual:
1. Tekan `Win+R`, ketik `taskschd.msc`, Enter.
2. *Create Task…* → beri nama "Bangunkan PC Bel".
3. Tab **Triggers** → *New* → *Weekly*, jam 06:30, centang hari.
4. Tab **Actions** → *New* → *Start a program* → pilih `BelSekolah.exe`.
5. Tab **Conditions** → centang **Wake the computer to run this task**; hilangkan centang
   *Start the task only if the computer is on AC power*.
6. OK.

Pengaturan Windows yang perlu dicek:
- *Control Panel → Power Options → Change plan settings → Change advanced power settings →
  Sleep → Allow wake timers* = **Enable**.
- Pada laptop, pastikan tutup layar tidak membuat PC hibernate tanpa sengaja.
- Pastikan "Require sign-in" setelah sleep = *Never* (Settings → Accounts → Sign-in options),
  agar layar jam langsung tampil.

## B. BIOS RTC Alarm (dari mati total)
1. Nyalakan PC, tekan **Del / F2 / F10 / Esc** (tergantung merek) untuk masuk BIOS.
2. Cari menu bernama mirip: **Power Management**, **APM**, **ACPI**.
3. Cari opsi: **Resume by RTC Alarm**, **Power On By RTC**, **RTC Wake**, **Wake on Alarm**.
4. Aktifkan, atur jam (mis. 06:30) dan hari (Everyday / tanggal).
5. Simpan (biasanya F10) dan keluar.
6. **Matikan "Fast Startup" Windows** (Control Panel → Power Options → *Choose what the power buttons do*
   → hilangkan centang *Turn on fast startup*). Fast Startup sering membuat RTC wake tidak bekerja.

Catatan: setelah menyala, Windows login otomatis (atur `netplwiz` → hilangkan centang
*Users must enter a user name and password*) lalu aplikasi berjalan lewat auto-start.

## C. Menyala saat listrik masuk
BIOS → **Restore on AC Power Loss / AC Back / After Power Failure** = **Power On**.
Pasang timer listrik pada stopkontak PC: listrik dihidupkan jam 06:25 → PC menyala sendiri.
Jangan biarkan timer *memutus* listrik saat PC masih menyala — gunakan Auto-OFF lebih dulu.

## D. Wake-on-LAN
1. BIOS: aktifkan **Wake on LAN / Power On by PCI-E**.
2. Windows: *Device Manager → Network adapters → (kartu LAN) → Properties → Power Management* →
   centang *Allow this device to wake the computer*; tab *Advanced* → *Wake on Magic Packet* = Enabled.
3. Kirim "magic packet" dari PC/HP lain di jaringan yang sama pada jam yang ditentukan
   (banyak aplikasi gratis "Wake On LAN" di Android/Windows). Biasanya hanya bekerja lewat kabel LAN.

## Batasan yang perlu diketahui
- Wake timer tidak bekerja bila PC **mati total** atau **listrik putus**.
- Beberapa laptop menonaktifkan wake timer saat memakai baterai.
- Pembaruan Windows bisa menyalakan ulang PC di luar jadwal; atur *Active hours* di Windows Update.
