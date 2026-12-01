import os
import sys
import sqlite3
from pathlib import Path

import pymupdf

from ingest_assets import FIG_RE, caption_blocks

DB = "knowledge.db"
PDF_DIR = Path("pdfs")

DASY = "21-ind-DASYURIDS.pdf"
MED = "Medicine of Australian Mammals (VetBooks.ir).pdf"
DENI = "Middle–Late Pleistocene Denisovans and unresolved Homo in southern China.pdf"

# 已確認正確的圖：(頁, 圖號)
EXPECT_FIG = {
    DASY: [(15, "21.4"), (21, "21.6")],
    MED: [(33, "2.2"), (34, "2.3"), (96, "5.3"), (130, "6.7"),
          (274, "8.9"), (378, "10.2"), (573, "17.4"), (614, "18.3")],
    DENI: [(2, "1"), (4, "2"), (5, "3")],
}
# 圖的總數（規則改動後應該保持不變）
FIG_COUNT = {DASY: 9, MED: 128, DENI: 3}

# 應該以圖片保存的表：(頁, 表號)
EXPECT_TABLE_IMG = {
    MED: [(38, "2.1"), (75, "4.1")],
}
# 不應該以 CSV 保存的表（擠成一格或旋轉文字的錯誤表）
NOT_CSV = {
    MED: [(38, "2.1"), (43, "2.2"), (80, "4.4"), (88, "4.6")],

}

fails = 0


def check(ok: bool, msg: str) -> None:
    global fails
    print(("通過" if ok else "失敗") + "｜" + msg)
    if not ok:
        fails += 1


def doc_id(conn, name):
    row = conn.execute("SELECT id FROM documents WHERE filename = ?", (name,)).fetchone()
    return row[0] if row else None


def main() -> None:
    conn = sqlite3.connect(DB)

    for name in EXPECT_FIG:
        d = doc_id(conn, name)
        if d is None:
            check(False, f"{name} 尚未匯入")
            continue
        saved = set(conn.execute("SELECT page_no, fig_no FROM doc_figures WHERE document_id = ?", (d,)))

        for page, fig in EXPECT_FIG[name]:
            check((page, fig) in saved, f"{name[:10]} 圖 {fig}（第 {page} 頁）已入庫")

        n = conn.execute("SELECT COUNT(*) FROM doc_figures WHERE document_id = ?", (d,)).fetchone()[0]
        if name in FIG_COUNT:

            check(n == FIG_COUNT[name], f"{name[:10]} 圖總數 {n}（預期 {FIG_COUNT[name]}）")

        # 所有圖片檔都存在
        paths = [p for (p,) in conn.execute("SELECT image_path FROM doc_figures WHERE document_id = ?", (d,))]
        missing_files = [p for p in paths if not os.path.exists(p)]
        check(not missing_files, f"{name[:10]} 圖片檔案齊全（缺 {len(missing_files)} 個）")

        # 有圖說但未入庫的情況
        if not (PDF_DIR / name).exists():
            print(f"略過｜{name[:10]} 找不到原始 PDF，不做圖說比對")
            continue
        pdf = pymupdf.open(PDF_DIR / name)
        gaps = []
        for page in pdf:
            for _, num, _ in caption_blocks(page, FIG_RE):
                if (page.number + 1, num) not in saved:
                    gaps.append((page.number + 1, num))
        check(not gaps, f"{name[:10]} 圖說皆已入庫（未入庫 {len(gaps)} 個）")

    for name, cases in EXPECT_TABLE_IMG.items():
        d = doc_id(conn, name)
        imgs = set(conn.execute("SELECT page_no, table_no FROM doc_table_images WHERE document_id = ?", (d,)))
        for page, t in cases:
            check((page, t) in imgs, f"{name[:10]} 表 {t}（第 {page} 頁）改存圖片")

    for name, cases in NOT_CSV.items():
        d = doc_id(conn, name)
        csvs = set(conn.execute("SELECT page_no, table_no FROM doc_tables WHERE document_id = ?", (d,)))
        for page, t in cases:
            check((page, t) not in csvs, f"{name[:10]} 表 {t}（第 {page} 頁）不是錯誤 CSV")

    # 手動加入的 Table 21.1：第 11 頁應有 42 個儲存格
    d = doc_id(conn, DASY)
    cells = conn.execute(
        "SELECT COUNT(*) FROM table_cells tc JOIN doc_tables t ON tc.table_id = t.id "

        "WHERE t.document_id = ? AND t.page_no = 11",
        (d,),
    ).fetchone()[0]
    check(cells == 42, f"Dasyuridae 表 21.1 儲存格 {cells}（預期 42）")

    print(f"\n結果：{'全部通過' if fails == 0 else f'有 {fails} 項失敗'}")
    sys.exit(0 if fails == 0 else 1)

if __name__ == "__main__":
    main()
