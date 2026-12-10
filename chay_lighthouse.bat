@echo off
rem Mo Lighthouse tren may nay: API (cong 8000) va giao dien (cong 8501), moi cai mot cua so.
rem Tat: dong hai cua so do (hoac Ctrl+C trong tung cua so).
cd /d "%~dp0"

set "PY=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if not exist "%PY%" set "PY=python"

start "Lighthouse - API (cong 8000)" cmd /k ""%PY%" -X utf8 -m uvicorn api.main:app --port 8000"
timeout /t 6 /nobreak >nul
start "Lighthouse - giao dien (cong 8501)" cmd /k ""%PY%" -m streamlit run giao_dien/app.py --server.port 8501"
