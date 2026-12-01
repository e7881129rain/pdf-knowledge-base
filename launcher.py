import os
import sys
import threading
import time
import webbrowser

from streamlit.web import cli as stcli

# 工作目錄設為 EXE 所在的資料夾，讓相對路徑（knowledge.db、pdfs、images）正確
BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
os.chdir(BASE)


def open_browser() -> None:
    time.sleep(3)
    webbrowser.open("http://localhost:8501")


if __name__ == "__main__":
    threading.Thread(target=open_browser, daemon=True).start()
    sys.argv = [
        "streamlit", "run", os.path.join(BASE, "app.py"),
        "--global.developmentMode=false",
        "--server.headless=true",
    ]
    sys.exit(stcli.main())