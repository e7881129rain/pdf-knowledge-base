import sqlite3

import streamlit as st

import pdf_ingest
from search import DB_PATH

st.set_page_config(page_title="文件分類", layout="wide")
st.title("文件分類")

msg = st.session_state.pop("saved_msg", None)
if msg:
    st.success(msg)

CUSTOM = "自訂…"
PRESET = sorted({t for _, t in pdf_ingest.DOC_TYPE_RULES} | {"其他"})

conn = sqlite3.connect(DB_PATH)
rows = conn.execute("SELECT id, filename, doc_type FROM documents ORDER BY filename").fetchall()
db_types = [r[0] for r in conn.execute(
    "SELECT DISTINCT doc_type FROM documents WHERE doc_type IS NOT NULL AND doc_type != ''"
).fetchall()]
conn.close()

TYPES = sorted(set(PRESET) | set(db_types))
CUSTOM_ONLY = sorted(set(db_types) - set(PRESET))  # 只有自訂存過、可以刪除的分類

if not rows:
    st.info("資料庫目前沒有文件。")

for doc_id, filename, current in rows:
    with st.container(border=True):

        c1, c2, c3 = st.columns([4, 3, 1])
        c1.write(f"**{filename}**")

        idx = TYPES.index(current) if current in TYPES else len(TYPES)
        choice = c2.selectbox(
            "分類", TYPES + [CUSTOM], index=idx,
            key=f"sel_{doc_id}", label_visibility="collapsed",
        )
        if choice == CUSTOM:
            target = c2.text_input(
                "自訂分類名稱",
                value=current or "",
                key=f"cus_{doc_id}",
            ).strip()
        else:
            target = choice

        if c3.button("儲存", key=f"save_{doc_id}") and target and target != current:
            conn = sqlite3.connect(DB_PATH)
            conn.execute("UPDATE documents SET doc_type = ? WHERE id = ?", (target, doc_id))
            conn.commit()
            conn.close()
            st.session_state["saved_msg"] = f"✅ 「{filename}」已儲存為「{target}」"
            st.rerun()

# ---------- 刪除自訂分類 ----------
st.divider()
st.subheader("刪除自訂分類")

if not CUSTOM_ONLY:
    st.caption("目前沒有可刪除的自訂分類。預設分類（定義在 pdf_ingest.py）不能在這裡刪除。")
else:

    to_delete = st.selectbox("選擇要刪除的分類", CUSTOM_ONLY, key="del_type")

    conn = sqlite3.connect(DB_PATH)
    count = conn.execute("SELECT COUNT(*) FROM documents WHERE doc_type = ?", (to_delete,)).fetchone()[0]
    conn.close()

    replacement_opts = [t for t in TYPES if t != to_delete]
    default_idx = replacement_opts.index("其他") if "其他" in replacement_opts else 0
    replacement = st.selectbox("這些文件改為", replacement_opts, index=default_idx, key="del_repl")

    st.write(f"目前有 {count} 份文件使用「{to_delete}」。")
    confirm = st.checkbox("我確認要刪除此分類", key="del_confirm")

    if st.button("刪除分類", disabled=not confirm):
        conn = sqlite3.connect(DB_PATH)
        conn.execute("UPDATE documents SET doc_type = ? WHERE doc_type = ?", (replacement, to_delete))
        conn.commit()
        conn.close()
        st.session_state["saved_msg"] = f"✅ 已刪除「{to_delete}」，{count} 份文件改為「{replacement}」"
        st.rerun()