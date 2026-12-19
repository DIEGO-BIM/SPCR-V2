@echo off
chcp 65001 >nul
title Appi electrico — IEC 62305
cd /d "%~dp0"
if exist "%~dp0app.py" if exist "C:\Python314\pythonw.exe" (
  start "" "C:\Python314\pythonw.exe" "%~dp0lanzar.py"
  goto :eof
)
if exist "%~dp0app.py" (
  pythonw "%~dp0lanzar.py"
  if errorlevel 1 python "%~dp0lanzar.py"
  goto :eof
)
if exist "%~dp0AppiElectrico.exe" (
  start "" "%~dp0AppiElectrico.exe"
  goto :eof
)
pythonw "%~dp0lanzar.py"
if errorlevel 1 python "%~dp0lanzar.py"
