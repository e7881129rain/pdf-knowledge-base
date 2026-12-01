import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from make_prompt import build_prompt
from search import search, DB_PATH

OUT_DIR = Path("output")
KEYWORD_FILE = Path("keywords.txt")
HITS_PER_KEYWORD = 10
FETCH_LIMIT = 40  # 先多抓一些，過濾後再取前 10 筆
TOC_PATTERN = re.compile(r"[一二三四五六七八九十]、")
PAGE_FOOTER = re.compile(r"Page\s+\d+\s+of\s+\d+", re.IGNORECASE)


def safe_name(keyword: str) -> str:
    return re.sub(r'[\\/:*?"<>|\s]', "_", keyword)


def is_toc(text: str) -> bool:
    """段落中有多個章節編號（一、二、三…），通常是目錄頁。"""
    return len(TOC_PATTERN.findall(text)) >= 4


def clean_text(text: str) -> str:
    """移除頁尾雜訊，例如 Page 1 of 4。"""
    return PAGE_FOOTER.sub("", text).strip()


def draft_section(conn: sqlite3.Connection, keyword: str) -> str:
    rows = search(conn, keyword, limit=FETCH_LIMIT)
    picked, seen = [], set()  # seen 只在本章節內去重
    for filename, page_no, raw in rows:
        text = clean_text(raw)
        if not text or text in seen or is_toc(text):
            continue
        seen.add(text)
        picked.append((filename, page_no, text))
        if len(picked) >= HITS_PER_KEYWORD:
            break

    lines = [f"## {keyword}（最多顯示 {HITS_PER_KEYWORD} 筆，本節 {len(picked)} 筆）", ""]
    if not picked:
        lines.append("（沒有找到相關段落）")
    for filename, page_no, text in picked:
        pos = text.find(keyword)
        start = max(0, pos - 30) if pos >= 0 else 0
        snippet = text[start:start + 120].replace("\n", " ")
        lines.append(f"- …{snippet}…")
        lines.append(f"  - 出處：{filename}，第 {page_no} 頁")
    lines.append("")
    return "\n".join(lines)


def load_keywords() -> list[str]:
    if len(sys.argv) > 1:
        return sys.argv[1:]
    if KEYWORD_FILE.exists():
        return [k.strip() for k in KEYWORD_FILE.read_text(encoding="utf-8").splitlines() if k.strip()]
    return []


def main() -> None:
    keywords = load_keywords()
    if not keywords:
        print("請在指令後面加上關鍵字，或在 keywords.txt 每行寫一個關鍵字。")
        return

    OUT_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    sections = [
        "# 報告草稿（自動整理）",
        f"產生時間：{datetime.now():%Y-%m-%d %H:%M}",
        "",
        "> 以下內容為資料庫中搜尋到的原文段落，尚未經過人工判讀。同一段落可能出現在多個章節，數字與表格可能是 OCR 辨識結果，請核對原文。",
        "",
    ]

    for kw in keywords:
        prompt_path = OUT_DIR / f"prompt_{safe_name(kw)}.txt"
        prompt_path.write_text(build_prompt(kw), encoding="utf-8")
        print(f"[提示詞] {prompt_path}")
        sections.append(draft_section(conn, kw))

    conn.close()

    draft_path = OUT_DIR / "report_draft.md"
    draft_path.write_text("\n".join(sections), encoding="utf-8")
    print(f"[報告草稿] {draft_path.resolve()}")


if __name__ == "__main__":
    main()