import sqlite3

import streamlit as st

from manage_db import delete_document
from search import DB_PATH

st.set_page_config(page_title="管理文件", layout="wide")
st.title("管理資料庫中的文件")

if "msg" in st.session_state:
    st.success(st.session_state.pop("msg"))

conn = sqlite3.connect(DB_PATH)
docs = conn.execute("SELECT id, filename FROM documents ORDER BY filename").fetchall()

if not docs:
    conn.close()
    st.info("資料庫目前沒有文件。")
    st.stop()

st.write("勾選要刪除的文件：")
selected = []
for doc_id, name in docs:
    n_chunks = conn.execute("SELECT COUNT(*) FROM chunks WHERE document_id = ?", (doc_id,)).fetchone()[0]
    n_fig = conn.execute("SELECT COUNT(*) FROM doc_figures WHERE document_id = ?", (doc_id,)).fetchone()[0]
    n_timg = conn.execute("SELECT COUNT(*) FROM doc_table_images WHERE document_id = ?", (doc_id,)).fetchone()[0]
    n_csv = conn.execute("SELECT COUNT(*) FROM doc_tables WHERE document_id = ?", (doc_id,)).fetchone()[0]
    label = f"{name}（文字段落 {n_chunks}｜圖 {n_fig}｜表格圖片 {n_timg}｜CSV 表 {n_csv}）"
    if st.checkbox(label, key=f"del_{doc_id}"):
        selected.append((doc_id, name))


st.divider()
delete_files = st.checkbox("同時刪除 PDF 原檔、圖片與 CSV（無法復原）")
confirm = st.checkbox("我確認要刪除所選文件（無法復原）")

if st.button("刪除所選文件", type="primary", disabled=not (selected and confirm)):
    for doc_id, name in selected:
        delete_document(conn, doc_id, delete_files=delete_files)
    conn.close()
    st.session_state["msg"] = f"已刪除 {len(selected)} 份文件。"
    st.rerun()

conn.close()