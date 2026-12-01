import html
import sqlite3
from datetime import datetime
from pathlib import Path

import streamlit as st

import pdf_ingest
from ingest_assets import ingest_document
import batch_report
from make_prompt import build_prompt
from search import search, DB_PATH


PDF_DIR = pdf_ingest.PDF_DIR
KEYWORD_FILE = Path("keywords.txt")
PDF_DIR.mkdir(exist_ok=True)

st.set_page_config(page_title="PDF 知識庫", layout="wide")
st.title("PDF 知識庫")


def get_stats():
    conn = sqlite3.connect(DB_PATH)
    stats = (
        conn.execute("SELECT count(*) FROM documents").fetchone()[0],
        conn.execute("SELECT count(*) FROM chunks").fetchone()[0],
        conn.execute("SELECT count(*) FROM rejected_chunks").fetchone()[0],
    )
    conn.close()
    return stats


def highlight(snippet: str, keyword: str) -> str:
    """先轉義 HTML，再把關鍵字包上螢光標記。"""
    escaped = html.escape(snippet)
    escaped_kw = html.escape(keyword)
    return escaped.replace(
        escaped_kw,
        f'<mark style="background:#ffe08a;padding:0 2px;border-radius:3px">{escaped_kw}</mark>',
    )


docs, chunks, rejected = get_stats()
with st.sidebar:
    st.header("資料庫狀態")
    st.metric("文件數", docs)
    st.metric("保留段落", chunks)
    st.metric("待確認段落", rejected)

tab_search, tab_upload, tab_report = st.tabs(["🔍 搜尋", "📄 上傳文件", "📝 產生報告"])

# ---------- 搜尋 ----------
with tab_search:
    keyword = st.text_input("輸入關鍵字", key="search_kw")
    limit = st.slider("最多顯示筆數", 5, 50, 10)
    if keyword:
        conn = sqlite3.connect(DB_PATH)
        raw_rows = search(conn, keyword, limit=limit * 4)  # 多抓一些，過濾後再取前幾筆
        conn.close()

        rows = []
        for filename, page_no, text in raw_rows:
            if batch_report.is_toc(text):
                continue
            rows.append((filename, page_no, batch_report.clean_text(text)))
            if len(rows) >= limit:
                break

        st.write(f"找到 {len(rows)} 筆（已略過目錄頁）")
        for filename, page_no, text in rows:
            pos = text.find(keyword)
            start = max(0, pos - 40) if pos >= 0 else 0
            snippet = text[start:start + 160].replace("\n", " ")
            with st.container(border=True):
                st.markdown(f"…{highlight(snippet, keyword)}…", unsafe_allow_html=True)
                st.caption(f"{filename}，第 {page_no} 頁")

# ---------- 上傳 ----------
with tab_upload:
    files = st.file_uploader("選擇 PDF（可多選）", type="pdf", accept_multiple_files=True)
    if files and st.button("開始匯入"):
        conn = sqlite3.connect(DB_PATH)
        pdf_ingest.init_db(conn)
        total_files = len(files)
        overall = st.progress(0, text="準備中…")

        for i, f in enumerate(files, start=1):
            path = PDF_DIR / f.name
            path.write_bytes(f.getbuffer())

            overall.progress((i - 1) / total_files, text=f"[{i}/{total_files}] 匯入文字：{f.name}")
            pdf_ingest.import_pdf(conn, path)

            page_bar = st.progress(0, text="抽取圖與表格…")

            def on_page(done, total, name=f.name):
                page_bar.progress(done / total, text=f"抽取圖與表格：{name}（第 {done}/{total} 頁）")

            ingest_document(conn, path, progress=on_page)
            page_bar.empty()
            overall.progress(i / total_files, text=f"完成 {i}/{total_files}：{f.name}")

        conn.close()
        st.success("匯入完成（文字、圖與表格都已處理）。")
        st.rerun()

# ---------- 報告 ----------
with tab_report:
    default = KEYWORD_FILE.read_text(encoding="utf-8") if KEYWORD_FILE.exists() else ""
    text = st.text_area("關鍵字（每行一個）", value=default, height=150)

    if st.button("產生報告草稿", type="primary"):
        keywords = [k.strip() for k in text.splitlines() if k.strip()]
        if not keywords:
            st.warning("請至少輸入一個關鍵字。")
        else:
            KEYWORD_FILE.write_text("\n".join(keywords), encoding="utf-8")
            conn = sqlite3.connect(DB_PATH)
            sections = [
                "# 報告草稿（自動整理）",
                f"產生時間：{datetime.now():%Y-%m-%d %H:%M}",
                "",
                "> 以下內容為資料庫中搜尋到的原文段落，尚未經過人工判讀。同一段落可能出現在多個章節，數字與表格可能是 OCR 辨識結果，請核對原文。",
                "",
            ]
            prompts = {}
            for kw in keywords:
                prompts[kw] = build_prompt(kw)
                sections.append(batch_report.draft_section(conn, kw))
            conn.close()
            st.session_state["draft"] = "\n".join(sections)
            st.session_state["prompts"] = prompts

    if "draft" in st.session_state:
        st.download_button(
            "下載報告草稿（.md）",
            st.session_state["draft"],
            file_name="report_draft.md",
        )
        st.markdown(st.session_state["draft"])
        for kw, p in st.session_state["prompts"].items():
            with st.expander(f"提示詞：{kw}"):
                st.code(p, language=None)
                st.download_button(
                    f"下載 {kw} 的提示詞",
                    p,
                    file_name=f"prompt_{kw}.txt",
                    key=f"dl_{kw}",
                )