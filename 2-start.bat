@echo off
cd /d "%~dp0"
call env.bat
echo Starting...
uv\uv.exe pip install -q --python venv\Scripts\python.exe -r requirements.txt
start "" venv\Scripts\pythonw.exe guard.py
