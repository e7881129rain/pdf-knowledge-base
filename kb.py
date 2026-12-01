import argparse
import sqlite3
from datetime import datetime
from pathlib import Path

import pdf_ingest
import batch_report
from make_prompt import build_prompt
from search import search, DB_PATH

KEYWORD_FILE = Path("keywords.txt")
OUT_DIR = Path("output")


def cmd_add(_args) -> None:
    pdf_ingest.PDF_DIR.mkdir(exist_ok=True)
    pdfs = sorted(pdf_ingest.PDF_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"請把 PDF 放進 {pdf_ingest.PDF_DIR.resolve()}")
        return
    with sqlite3.connect(DB_PATH) as conn:
        pdf_ingest.init_db(conn)
        for path in pdfs:
            pdf_ingest.import_pdf(conn, path)
    print("完成匯入。")


def cmd_search(args) -> None:
    conn = sqlite3.connect(DB_PATH)
    rows = search(conn, args.keyword, limit=args.limit)
    conn.close()
    print(f"「{args.keyword}」找到 {len(rows)} 筆")
    for filename, page_no, text in rows:
        pos = text.find(args.keyword)
        start = max(0, pos - 30) if pos >= 0 else 0
        snippet = text[start:start + 120].replace("\n", " ")
        print(f"  - …{snippet}…")
        print(f"    出處：{filename}，第 {page_no} 頁")


def cmd_report(_args) -> None:
    if not KEYWORD_FILE.exists():
        print("找不到 keywords.txt，請先建立，每行一個關鍵字。")
        return
    keywords = [k.strip() for k in KEYWORD_FILE.read_text(encoding="utf-8").splitlines() if k.strip()]
    if not keywords:
        print("keywords.txt 是空的。")
        return

    OUT_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    sections = [
        "# 報告草稿（自動整理）",
        f"產生時間：{datetime.now():%Y-%m-%d %H:%M}",
        "",
        "> 以下內容為資料庫中搜尋到的原文段落，尚未經過人工判讀。數字與表格可能是 OCR 辨識結果，請核對原文。",
        "",
    ]
    for kw in keywords:
        prompt_path = OUT_DIR / f"prompt_{batch_report.safe_name(kw)}.txt"
        prompt_path.write_text(build_prompt(kw), encoding="utf-8")
        sections.append(batch_report.draft_section(conn, kw))
    conn.close()

    draft = OUT_DIR / "report_draft.md"
    draft.write_text("\n".join(sections), encoding="utf-8")
    print(f"已產生 {len(keywords)} 個關鍵字的提示詞與報告草稿：{draft.resolve()}")


def cmd_status(_args) -> None:
    conn = sqlite3.connect(DB_PATH)
    docs = conn.execute("SELECT count(*) FROM documents").fetchone()[0]
    chunks = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    rejected = conn.execute("SELECT count(*) FROM rejected_chunks").fetchone()[0]
    conn.close()
    print(f"文件數：{docs}")
    print(f"保留段落：{chunks}")
    print(f"待確認段落：{rejected}")


def main() -> None:
    parser = argparse.ArgumentParser(description="PDF 知識庫工具")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("add", help="匯入 pdfs 資料夾的新文件").set_defaults(func=cmd_add)

    p_search = sub.add_parser("search", help="搜尋關鍵字")
    p_search.add_argument("keyword")
    p_search.add_argument("--limit", type=int, default=10)
    p_search.set_defaults(func=cmd_search)

    sub.add_parser("report", help="依 keywords.txt 產生報告草稿與提示詞").set_defaults(func=cmd_report)
    sub.add_parser("status", help="顯示資料庫狀態").set_defaults(func=cmd_status)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()