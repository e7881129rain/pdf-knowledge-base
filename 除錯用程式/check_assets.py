import sqlite3

from search import DB_PATH

conn = sqlite3.connect(DB_PATH)

print("== 圖說抽查（每份文件前 5 筆）")
docs = conn.execute("SELECT id, filename FROM documents").fetchall()
for doc_id, filename in docs:
    rows = conn.execute(
        "SELECT page_no, fig_no, substr(caption, 1, 80) FROM doc_figures WHERE document_id = ? ORDER BY page_no LIMIT 5",
        (doc_id,),
    ).fetchall()
    if not rows:
        continue
    print(f"\n[{filename}]")
    for page, fig, cap in rows:
        print(f"  第 {page} 頁｜圖 {fig}｜{cap}")

print("\n== 表格抽查（前 5 筆，每筆顯示前 3 列）")
tables = conn.execute(
    "SELECT id, page_no, table_no, substr(title, 1, 60), csv_path FROM doc_tables LIMIT 5"
).fetchall()
for tid, page, tno, title, path in tables:
    print(f"\n第 {page} 頁｜表 {tno}｜{title}")
    cells = conn.execute(
        "SELECT row_no, col_no, value FROM table_cells WHERE table_id = ? AND row_no <= 3 ORDER BY row_no, col_no",
        (tid,),
    ).fetchall()
    last = None
    line = []
    for row_no, col_no, value in cells:

        if row_no != last and line:
            print("   ", " | ".join(line))
            line = []
        last = row_no
        line.append(value)
    if line:
        print("   ", " | ".join(line))
        
print("\n== 表格圖片（前 5 筆）")
imgs = conn.execute(
    "SELECT page_no, table_no, image_path FROM doc_table_images ORDER BY page_no LIMIT 5"
).fetchall()
for page, tno, path in imgs:
    print(f"  第 {page} 頁｜表 {tno}｜{path}")
print("表格圖片總數：", conn.execute("SELECT COUNT(*) FROM doc_table_images").fetchone()[0])