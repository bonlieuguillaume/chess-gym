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
if not "%~1"=="--sans-ouvrir" start "" "app\chess-gym.html"
