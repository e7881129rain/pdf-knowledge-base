import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from search import DB_PATH

st.set_page_config(page_title="圖表與表格", layout="wide")
st.title("圖表與表格")

conn = sqlite3.connect(DB_PATH)
docs = conn.execute("SELECT id, filename FROM documents ORDER BY filename").fetchall()
if not docs:
    st.info("資料庫還沒有文件。")
    st.stop()

names = {fname: did for did, fname in docs}
choice = st.selectbox("選擇文件", list(names.keys()))
doc_id = names[choice]
keyword = st.text_input("搜尋圖說或表格標題（留空顯示全部）").strip()


def fetch(sql: str, params: list, text_cols: tuple) -> list:
    if keyword:
        cond = " OR ".join(f"{c} LIKE ?" for c in text_cols)
        sql += f" AND ({cond})"
        params = params + [f"%{keyword}%"] * len(text_cols)
    return conn.execute(sql + " ORDER BY page_no", params).fetchall()


def show_image(path: str, label: str) -> None:
    p = Path(path)

    if p.exists():
        st.image(str(p), caption=label)
    else:
        st.warning(f"找不到圖片檔案：{path}")


tab_fig, tab_timg, tab_csv = st.tabs(["圖", "表格圖片", "表格資料（CSV）"])

with tab_fig:
    rows = fetch(
        "SELECT page_no, fig_no, caption, image_path FROM doc_figures WHERE document_id = ?",
        [doc_id], ("caption",),
    )
    st.caption(f"共 {len(rows)} 張圖")
    for page, fig_no, caption, path in rows:
        show_image(path, f"第 {page} 頁｜圖 {fig_no}｜{caption[:120]}")
        st.divider()

with tab_timg:
    rows = fetch(
        "SELECT page_no, table_no, title, image_path FROM doc_table_images WHERE document_id = ?",
        [doc_id], ("title",),
    )
    st.caption(f"共 {len(rows)} 張表格圖片")
    for page, table_no, title, path in rows:
        show_image(path, f"第 {page} 頁｜表 {table_no}｜{title[:120]}")
        st.divider()

with tab_csv:

    rows = conn.execute(
        "SELECT id, page_no, table_no, title, csv_path FROM doc_tables WHERE document_id = ? ORDER BY page_no",
        (doc_id,),
    ).fetchall()
    if keyword:
        rows = [r for r in rows if keyword in (r[3] or "")]
    st.caption(f"共 {len(rows)} 張 CSV 表格")
    for tid, page, table_no, title, csv_path in rows:
        st.markdown(f"**第 {page} 頁｜表 {table_no}**　{title[:120]}")
        p = Path(csv_path)
        if p.exists():
            st.dataframe(pd.read_csv(p, encoding="utf-8-sig"), use_container_width=True)
        else:
            st.warning(f"找不到 CSV：{csv_path}")
        st.divider()
