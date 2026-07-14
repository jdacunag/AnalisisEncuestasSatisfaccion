@echo off
cd /d "%~dp0"

call venv\Scripts\activate.bat

if not exist "venv\Scripts\activate.bat" (
    echo Error: No se encontro el entorno virtual.
    pause
    exit /b 1
)

python -m pip install -r requirements.txt >nul 2>&1

python -m streamlit run app/main.py

pause