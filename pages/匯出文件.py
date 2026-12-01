import sqlite3
from pathlib import Path

import streamlit as st

from export_md import export_document
from search import DB_PATH

st.set_page_config(page_title="匯出文件", layout="wide")
st.title("匯出文件為 Markdown")

conn = sqlite3.connect(DB_PATH)
docs = conn.execute("SELECT id, filename FROM documents ORDER BY filename").fetchall()
if not docs:
    st.info("資料庫還沒有文件。")
    st.stop()

names = {fname: did for did, fname in docs}
choice = st.selectbox("選擇文件", list(names.keys()))

if st.button("產生 Markdown", type="primary"):
    out_path = export_document(conn, names[choice])
    st.session_state["export"] = (str(out_path), out_path.read_text(encoding="utf-8"))

conn.close()

if "export" in st.session_state:
    path, content = st.session_state["export"]
    st.success(f"已存到：{path}")
    st.download_button("下載 .md", content, file_name=Path(path).name)
    with st.expander("預覽內容"):
        st.markdown(content)