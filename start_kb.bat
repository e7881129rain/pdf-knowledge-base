@echo off
cd /d "%~dp0"
start "" /min cmd /c "timeout /t 5 /nobreak >nul & start msedge --app=http://localhost:8501"
pdf-env\Scripts\python.exe -m streamlit run app.py --server.headless true