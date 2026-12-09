@echo off
cd /d "%~dp0"
if exist BelSekolah.exe (
  BelSekolah.exe --reset-pin
) else (
  python main.py --reset-pin
)
echo PIN pengaturan sudah dihapus.
pause
