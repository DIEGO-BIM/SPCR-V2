@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  Instalando dependencias (Flask, python-docx, matplotlib)...
python -m pip install -r requirements.txt -q
if errorlevel 1 (
  echo No se pudo instalar. Verifique que Python este en el PATH.
  pause
  exit /b 1
)
echo  Abriendo http://127.0.0.1:5001
start "" "http://127.0.0.1:5001"
python app.py
pause
