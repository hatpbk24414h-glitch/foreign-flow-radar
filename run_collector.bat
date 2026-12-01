@echo off
cd /d "%~dp0"
echo Dang khoi dong Foreign Flow Radar Dashboard...

if exist ".venv\Scripts\python.exe" goto run_venv
py -3 -c "import streamlit" >nul 2>&1
if not errorlevel 1 goto run_py
python -c "import streamlit" >nul 2>&1
if not errorlevel 1 goto run_python

echo Chua co thu vien streamlit, dang tao .venv va cai dat thu vien...
py -3 -m venv .venv >nul 2>&1 || python -m venv .venv
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt

:run_venv
".venv\Scripts\python.exe" -m streamlit run src/app/dashboard.py
pause
exit /b 0

:run_py
py -3 -m streamlit run src/app/dashboard.py
pause
exit /b 0

:run_python
python -m streamlit run src/app/dashboard.py
pause
exit /b 0
