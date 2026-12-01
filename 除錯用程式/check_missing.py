import sqlite3
import sys
from pathlib import Path

import pymupdf

from ingest_assets import FIG_RE, caption_blocks

pdf_path = Path(sys.argv[1])
doc = pymupdf.open(pdf_path)
conn = sqlite3.connect("knowledge.db")

row = conn.execute("SELECT id FROM documents WHERE filename = ?", (pdf_path.name,)).fetchone()
saved = set(conn.execute(
    "SELECT page_no, fig_no FROM doc_figures WHERE document_id = ?", (row[0],)
))

missing = 0
for page in doc:
    for cap, num, text in caption_blocks(page, FIG_RE):
        if (page.number + 1, num) not in saved:
            missing += 1
            print(f"未入庫：第 {page.number + 1} 頁 圖 {num}  {text[:40]!r}")
print(f"共 {missing} 筆未入庫")