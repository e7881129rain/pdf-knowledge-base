import sqlite3

import streamlit as st

from search import DB_PATH

st.set_page_config(page_title="待確認段落", layout="wide")
st.title("待確認段落")

MAX_SHOW = 50  # 一次最多顯示幾筆，避免頁面太長


def load_rows(filename: str):
    conn = sqlite3.connect(DB_PATH)
    sql = """
        SELECT r.id, r.document_id, d.filename, r.page_no, r.seq, r.text, r.readable_ratio
        FROM rejected_chunks r
        JOIN documents d ON d.id = r.document_id
    """
    params = []
    if filename != "全部":
        sql += " WHERE d.filename = ?"
        params.append(filename)
    sql += " ORDER BY d.filename, r.page_no, r.seq"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows


def list_filenames():
    conn = sqlite3.connect(DB_PATH)
    names = [r[0] for r in conn.execute(

        "SELECT DISTINCT d.filename FROM rejected_chunks r JOIN documents d ON d.id = r.document_id "
        "ORDER BY d.filename"
    ).fetchall()]
    conn.close()
    return names


def keep_row(row_id, document_id, page_no, seq, text):
    """保留：寫入正文與搜尋索引，並從待確認移除（與 pdf_ingest.py 的寫法相同）。"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute(
        "INSERT INTO chunks (document_id, page_no, seq, text) VALUES (?, ?, ?, ?)",
        (document_id, page_no, seq, text),
    )
    conn.execute("INSERT INTO chunks_fts (rowid, text) VALUES (?, ?)", (cur.lastrowid, text))
    conn.execute("DELETE FROM rejected_chunks WHERE id = ?", (row_id,))
    conn.commit()
    conn.close()


def discard_rows(row_ids):
    conn = sqlite3.connect(DB_PATH)
    conn.executemany("DELETE FROM rejected_chunks WHERE id = ?", [(i,) for i in row_ids])
    conn.commit()
    conn.close()


files = list_filenames()
choice = st.selectbox("篩選文件", ["全部"] + files)
rows = load_rows(choice)

st.write(f"共 {len(rows)} 筆待確認段落" + (f"（先顯示前 {MAX_SHOW} 筆）" if len(rows) > MAX_SHOW else ""))


for row_id, document_id, filename, page_no, seq, text, ratio in rows[:MAX_SHOW]:
    with st.container(border=True):
        st.caption(f"{filename}｜第 {page_no} 頁｜第 {seq} 段｜可讀比例 {ratio}")
        # 可以先在這裡修正文字（例如 OCR 錯字），再按保留
        st.text_area("內容（可修改後再保留）", value=text, key=f"text_{row_id}", height=80)
        c1, c2 = st.columns(2)
        if c1.button("保留", key=f"keep_{row_id}", type="primary"):
            keep_row(row_id, document_id, page_no, seq, st.session_state[f"text_{row_id}"].strip())
            st.rerun()
        if c2.button("丟棄", key=f"drop_{row_id}"):
            discard_rows([row_id])
            st.rerun()

if rows:
    st.divider()
    st.caption("以上為目前篩選結果。按下面的按鈕會一次丟棄「全部」列出的段落（不只前 50 筆）。")
    if st.checkbox("我確認要丟棄目前篩選的全部待確認段落"):
        if st.button("全部丟棄"):
            discard_rows([r[0] for r in rows])
            st.rerun()