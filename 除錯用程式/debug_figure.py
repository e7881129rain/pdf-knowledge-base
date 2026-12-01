import sys

import pymupdf

from ingest_assets import FIG_RE, caption_blocks, graphic_rects

pdf_path = sys.argv[1]
page_no = int(sys.argv[2])

doc = pymupdf.open(pdf_path)
page = doc[page_no - 1]
print(f"頁面高度：{page.rect.height:.1f}")

for cap, num, text in caption_blocks(page, FIG_RE):
    print(f"\n圖說 {num}：y0={cap.y0:.1f}，y1={cap.y1:.1f}，開頭文字：{text[:40]!r}")
    for r in graphic_rects(page):
        rel = "上方" if r.y1 <= cap.y0 + 2 else "下方"
        print(f"  圖形（{rel}）：y0={r.y0:.1f}，y1={r.y1:.1f}，x0={r.x0:.1f}，x1={r.x1:.1f}")