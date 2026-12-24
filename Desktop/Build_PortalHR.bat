@echo off
cd /d "%~dp0"
py -m pip install PySide6 requests pyinstaller || goto gagal
py -m PyInstaller --noconfirm --clean --windowed --name PortalHR --icon portal_hr.ico app_qt.py || goto gagal
if exist apikey.txt copy /y apikey.txt dist\PortalHR\ >nul
echo.
if not exist dist\PortalHR\apikey.txt echo PENTING: salin apikey.txt ke dist\PortalHR\ sebelum menjalankan.
echo SELESAI. Jalankan dist\PortalHR\PortalHR.exe
pause
exit /b
:gagal
echo BUILD GAGAL. Kirim tulisan di atas.
pause
