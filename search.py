import sqlite3
import sys

DB_PATH = "knowledge.db"


def fts_phrase(text: str) -> str:
    # 把關鍵字包成雙引號，當成一般字串比對，避免 . - : 等符號被當成語法
    return '"' + text.replace('"', '""') + '"'


def search(conn: sqlite3.Connection, keyword: str, limit: int = 10):
    """3 字以上用 FTS（trigram）；較短的詞改用 LIKE。"""
    if len(keyword) >= 3:
        sql = """
            SELECT d.filename, ch.page_no, ch.text
            FROM chunks_fts f
            JOIN chunks ch ON ch.id = f.rowid
            JOIN documents d ON d.id = ch.document_id
            WHERE chunks_fts MATCH ?
            LIMIT ?
        """
        return conn.execute(sql, (fts_phrase(keyword), limit)).fetchall()

    sql = """
        SELECT d.filename, ch.page_no, ch.text
        FROM chunks ch
        JOIN documents d ON d.id = ch.document_id
        WHERE ch.text LIKE ?
        LIMIT ?
    """
    return conn.execute(sql, (f"%{keyword}%", limit)).fetchall()



def main() -> None:
    if len(sys.argv) < 2:
        print("用法：python search.py 關鍵字")
        return

    keyword = sys.argv[1]
    conn = sqlite3.connect(DB_PATH)
    rows = search(conn, keyword)

    print(f"「{keyword}」找到 {len(rows)} 筆（最多顯示 10 筆）")
    for filename, page_no, text in rows:
        # 在命中的位置前後各取一小段，方便閱讀
        pos = text.find(keyword)
        start = max(0, pos - 30) if pos >= 0 else 0
        snippet = text[start:start + 100].replace("\n", " ")
        print(f"  - {filename} 第 {page_no} 頁：…{snippet}…")


if __name__ == "__main__":
    main()
