@echo off
rem La commande "elobot". Fichier en ASCII pur : le dossier accentue vient de %~dp0, aucune page de code ne peut le casser.
setlocal
set "PYTHONUTF8=1"
for %%I in ("%~dp0..") do set "PYTHONPATH=%%~fI"
set "ENGINE=%PYTHONPATH%\..\PolyStrata"
if exist "%PYTHONPATH%\PolyStrata\terminal\setup.py" set "ENGINE=%PYTHONPATH%\PolyStrata"
if defined ELOBOT_ENGINE set "ENGINE=%ELOBOT_ENGINE%"
set "PY=%ENGINE%\terminal\.venv\Scripts\python.exe"
if not exist "%PY%" echo elobot : le moteur PolyStrata est introuvable dans "%ENGINE%". Lance d'abord install.cmd 1>&2 & exit /b 5
"%PY%" -m elobot %*
exit /b %errorlevel%
