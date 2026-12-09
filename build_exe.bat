@echo off
cd /d "%~dp0"
echo [1/3] Memasang PyInstaller dan Pillow (butuh internet sekali saja)...
python -m pip install --upgrade pyinstaller pillow
echo [2/3] Membuat BelSekolah.exe ...
python -m PyInstaller --noconfirm --clean --windowed --onedir --name BelSekolah --add-data "assets;assets" main.py
if errorlevel 1 goto gagal
echo [3/3] Menyalin alat bantu...
copy /y reset_pin.bat dist\BelSekolah\ >nul
xcopy /e /i /y docs dist\BelSekolah\docs >nul
echo.
echo Selesai! Salin folder dist\BelSekolah ke komputer bel (mis. C:\BelSekolah).
pause
exit /b 0
:gagal
echo Build GAGAL. Pastikan Python terpasang dan dicentang "Add to PATH".
pause
