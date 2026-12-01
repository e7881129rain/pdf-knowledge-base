import sqlite3
from pathlib import Path


def _table_has(conn, table: str, column: str) -> bool:
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name = ?", (table,)
    ).fetchone():
        return False
    return column in [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]


def delete_document(conn, doc_id: int, delete_files: bool = False, pdf_dir: Path = Path("pdfs")):
    """刪除一份文件及其所有相關資料。回傳被刪除的檔名，找不到則回傳 None。"""
    row = conn.execute("SELECT filename FROM documents WHERE id = ?", (doc_id,)).fetchone()
    if row is None:
        return None
    filename = row[0]

    # 先收集實體檔案路徑（圖片、CSV）
    paths = []
    for table, col in [("doc_figures", "image_path"),
                       ("doc_table_images", "image_path"),
                       ("doc_tables", "csv_path")]:
        if _table_has(conn, table, "document_id"):
            paths += [p for (p,) in conn.execute(
                f"SELECT {col} FROM {table} WHERE document_id = ?", (doc_id,)) if p]

    with conn:
        if _table_has(conn, "table_cells", "table_id") and _table_has(conn, "doc_tables", "document_id"):
            conn.execute(
                "DELETE FROM table_cells WHERE table_id IN (SELECT id FROM doc_tables WHERE document_id = ?)",

                (doc_id,))
        for table in ["doc_tables", "doc_figures", "doc_table_images", "rejected_chunks", "metadata"]:
            if _table_has(conn, table, "document_id"):
                conn.execute(f"DELETE FROM {table} WHERE document_id = ?", (doc_id,))
        if _table_has(conn, "chunks", "document_id"):
            conn.execute(
                "DELETE FROM chunks_fts WHERE rowid IN (SELECT id FROM chunks WHERE document_id = ?)",
                (doc_id,))
            conn.execute("DELETE FROM chunks WHERE document_id = ?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))

    if delete_files:
        for p in paths:
            Path(p).unlink(missing_ok=True)
        (pdf_dir / filename).unlink(missing_ok=True)

    return filename