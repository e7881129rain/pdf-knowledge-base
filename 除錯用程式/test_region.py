import sys

import pymupdf

from ingest_assets import FIG_RE, caption_blocks, figure_region

doc = pymupdf.open(sys.argv[1])
page_no = int(sys.argv[2])
page = doc[page_no - 1]

for cap, num, text in caption_blocks(page, FIG_RE):
    region = figure_region(page, cap)
    status = "找到" if region else "找不到"
    print(f"圖 {num}（{text[:20]!r}）：{status}  {region}")