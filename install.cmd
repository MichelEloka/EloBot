@echo off
rem Installe EloBot sous Windows : le moteur PolyStrata (version essayee avec EloBot), la commande elobot, EloBot Code.
rem Options, passees a install.py : --no-code  --no-path  --build  --uninstall
rem Fichier en ASCII pur, comme bin\elobot.cmd.
setlocal
set "PYTHONUTF8=1"
set "APP=%~dp0"
set "TAG=v0.2.20-poly.18"
set "ENGINE=%APP%PolyStrata"
if exist "%APP%..\PolyStrata\terminal\setup.py" set "ENGINE=%APP%..\PolyStrata"
if exist "%APP%PolyStrata\terminal\setup.py" set "ENGINE=%APP%PolyStrata"
if defined ELOBOT_ENGINE set "ENGINE=%ELOBOT_ENGINE%"
set "PY=%ENGINE%\terminal\.venv\Scripts\python.exe"

if exist "%ENGINE%\terminal\setup.py" goto engine
where git >nul 2>nul
if errorlevel 1 echo Git est introuvable. Installe-le depuis https://git-scm.com puis relance install.cmd. & exit /b 1
echo.
echo [1/2] Le moteur PolyStrata %TAG%
git -c advice.detachedHead=false clone -c core.longpaths=true --depth 1 --branch %TAG% https://github.com/simplexai-labs/PolyStrata.git "%ENGINE%"
if errorlevel 1 echo Le moteur n'est pas venu de GitHub. Regarde le message au-dessus et ta connexion, efface "%ENGINE%", puis relance install.cmd. & exit /b 1

:engine
if exist "%PY%" goto app
echo.
echo Python, puis l'examen de ce PC par PolyStrata :
call "%ENGINE%\START-HERE.bat" --check <nul
if not exist "%PY%" echo Le Python du moteur manque : regarde les messages au-dessus. & exit /b 1

:app
echo.
echo [2/2] EloBot
"%PY%" "%APP%install.py" %*
exit /b %errorlevel%
