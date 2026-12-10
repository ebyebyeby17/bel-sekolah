@echo off
cd /d "%~dp0"
echo [1/2] Memasang PyInstaller dan Pillow (butuh internet sekali saja)...
python -m pip install --upgrade pyinstaller pillow
echo [2/2] Membuat BelSekolah.exe (satu file)...
python -m PyInstaller --noconfirm --clean --windowed --onefile --noupx --name BelSekolah --icon assets\app.ico --version-file version_info.txt --add-data "assets;assets" main.py
if errorlevel 1 goto gagal
echo.
echo Selesai! Hasil: dist\BelSekolah.exe. Taruh di folder sendiri, mis. C:\BelSekolah
pause
exit /b 0
:gagal
echo Build GAGAL. Pastikan Python terpasang dan dicentang "Add to PATH".
pause
