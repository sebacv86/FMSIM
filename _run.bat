@echo off
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv || goto :nopy
  .venv\Scripts\python -m pip install -r requirements.txt || goto :fail
)
.venv\Scripts\python %1
pause
exit /b
:nopy
echo Falta Python 3. Instalalo desde python.org y volve a abrir este archivo.
pause
exit /b 1
:fail
echo Fallo la instalacion de las librerias.
rmdir /s /q .venv
pause
exit /b 1
