@echo off
rem Construit l interface a partir du repertoire, puis l ouvre dans le navigateur.
cd /d "%~dp0"
set "PY=%USERPROFILE%\miniforge3\envs\chess-gym\python.exe"
if not exist "%PY%" (
  echo Environnement Mamba introuvable. Lance : mamba env create -f environment.yml
  pause
  exit /b 1
)
"%PY%" app\build.py || (pause & exit /b 1)
if "%~1"=="--sans-ouvrir" exit /b 0
start "chess-gym" /min "%PY%" app\serveur.py
