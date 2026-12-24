@echo off
setlocal
cd /d "%~dp0"
py -3 backup_appwrite.py
if errorlevel 1 exit /b 1
echo Backup selesai. Periksa folder backups.
endlocal
