import sys

import pymupdf

from ingest_assets import BODY_RE, FIG_RE

doc = pymupdf.open(sys.argv[1])
for page in doc:
    for b in page.get_text("blocks"):
        t = b[4].strip()
        if FIG_RE.match(t) and BODY_RE.match(t):
            print(f"第 {page.number + 1} 頁：{t[:70]!r}")