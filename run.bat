@echo off
setlocal
cd /d "%~dp0"
title AI TRADING DESK PRO

rem 1) Find Python (3.9 or newer)
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto nopython
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if errorlevel 1 goto nopython

rem 2) Virtual environment
if exist ".venv\Scripts\python.exe" goto venvok
echo Creating virtual environment...
%PY% -m venv .venv
if errorlevel 1 goto fail
:venvok
call ".venv\Scripts\activate.bat"

rem 3) .env file
if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo Created .env file - open it in Notepad to add your API keys.
)

rem 4) Install packages only when requirements.txt changed
fc /b requirements.txt ".venv\req.installed" >nul 2>nul
if not errorlevel 1 goto mt5
echo Installing packages (first run only)...
python -m pip install --upgrade pip -q
pip install -r requirements.txt
if errorlevel 1 goto fail
copy /y requirements.txt ".venv\req.installed" >nul

rem 5) Optional: MetaTrader5 package, only when .env asks for it. A failure here never stops the app.
:mt5
findstr /b /i /c:"MARKET_DATA_PROVIDER=mt5" ".env" >nul 2>nul
if errorlevel 1 goto start
python -c "import MetaTrader5" >nul 2>nul
if not errorlevel 1 goto start
echo Installing the optional MetaTrader5 package...
pip install -r requirements-mt5.txt
if errorlevel 1 echo [WARNING] MetaTrader5 could not be installed - it needs Windows, 64-bit Python 3.9 to 3.12 and the MT5 terminal. Free data sources will be used instead.

:start
echo Starting AI TRADING DESK PRO...
python app.py
set "RC=%errorlevel%"
if "%RC%"=="0" goto end
if "%RC%"=="-1073741510" goto end
goto fail

:nopython
echo [ERROR] Python 3.9 or newer was not found (3.11 or 3.12 recommended).
echo         Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
echo         If Windows opened the Microsoft Store instead, install Python from python.org.
pause
exit /b 1

:fail
echo.
echo [ERROR] Something went wrong. Read the messages above.
pause
exit /b 1

:end
endlocal
