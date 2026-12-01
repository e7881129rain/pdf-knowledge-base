import csv
import sqlite3
import sys

from search import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS doc_figures (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id),
    page_no INTEGER,
    fig_no TEXT,
    caption TEXT,
    image_path TEXT
);
CREATE TABLE IF NOT EXISTS doc_tables (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id),
    page_no INTEGER,
    table_no TEXT,
    title TEXT,
    csv_path TEXT
);
CREATE TABLE IF NOT EXISTS table_cells (
    table_id INTEGER NOT NULL REFERENCES doc_tables(id),
    row_no INTEGER,
    col_no INTEGER,
    header TEXT,
    value TEXT
);
CREATE TABLE IF NOT EXISTS metadata (
    document_id INTEGER NOT NULL REFERENCES documents(id),

    key TEXT,
    value TEXT,
    page_no INTEGER
);
CREATE TABLE IF NOT EXISTS doc_table_images (
    id INTEGER PRIMARY KEY,
    document_id INTEGER,
    page_no INTEGER,
    table_no TEXT,
    title TEXT,
    image_path TEXT
);

"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn


def doc_id_for(conn, name_part: str) -> int:
    rows = conn.execute(
        "SELECT id, filename FROM documents WHERE filename LIKE ?", (f"%{name_part}%",)
    ).fetchall()
    if len(rows) != 1:
        raise SystemExit(f"文件名稱「{name_part}」對應到 {len(rows)} 筆，請寫得更精確。")
    return rows[0][0]


def add_figure(conn, doc: str, page: int, fig_no: str, caption: str, image: str) -> None:
    doc_id = doc_id_for(conn, doc)
    conn.execute(
        "INSERT INTO doc_figures (document_id, page_no, fig_no, caption, image_path) VALUES (?, ?, ?, ?, ?)",
        (doc_id, page, fig_no, caption, image),
    )
    conn.commit()
    print(f"已新增圖 {fig_no}（第 {page} 頁）")



def add_table(conn, doc: str, page: int, table_no: str, title: str, csv_path: str) -> None:
    doc_id = doc_id_for(conn, doc)
    cur = conn.execute(
        "INSERT INTO doc_tables (document_id, page_no, table_no, title, csv_path) VALUES (?, ?, ?, ?, ?)",
        (doc_id, page, table_no, title, csv_path),
    )
    table_id = cur.lastrowid

    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    header = rows[0]
    count = 0
    for row_no, row in enumerate(rows[1:], start=1):
        for col_no, value in enumerate(row):
            conn.execute(
                "INSERT INTO table_cells (table_id, row_no, col_no, header, value) VALUES (?, ?, ?, ?, ?)",
                (table_id, row_no, col_no, header[col_no] if col_no < len(header) else "", value),
            )
            count += 1
    conn.commit()
    print(f"已新增表 {table_no}（第 {page} 頁），共 {count} 個儲存格")


def show() -> None:
    conn = connect()
    for name, sql in [
        ("圖", "SELECT count(*) FROM doc_figures"),
        ("表", "SELECT count(*) FROM doc_tables"),
        ("表格儲存格", "SELECT count(*) FROM table_cells"),
    ]:
        print(f"{name}：{conn.execute(sql).fetchone()[0]}")



def main() -> None:
    if len(sys.argv) < 2:
        print("用法：")
        print("  python assets_db.py init")
        print("  python assets_db.py figure 文件關鍵字 頁碼 圖號 圖說 圖片路徑")
        print("  python assets_db.py table 文件關鍵字 頁碼 表號 標題 CSV路徑")
        print("  python assets_db.py show")
        return

    cmd = sys.argv[1]
    if cmd == "init":
        connect().close()
        print("資料表已建立。")
    elif cmd == "figure":
        _, _, doc, page, fig_no, caption, image = sys.argv
        add_figure(connect(), doc, int(page), fig_no, caption, image)
    elif cmd == "table":
        _, _, doc, page, table_no, title, csv_path = sys.argv
        add_table(connect(), doc, int(page), table_no, title, csv_path)
    elif cmd == "show":
        show()
    else:
        print(f"不認識的指令：{cmd}")


if __name__ == "__main__":
    main()