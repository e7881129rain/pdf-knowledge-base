@echo off
cd /d "%~dp0"

if not exist "pdf-env\Scripts\python.exe" (
    echo [錯誤] 找不到 pdf-env 虛擬環境。
    echo 請依照安裝說明，在這個資料夾重新建立 pdf-env。
    pause
    exit /b 1
)

"pdf-env\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 (
    echo [錯誤] 啟動失敗，請把上面的訊息保留下來。
    pause
)