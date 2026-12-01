import hashlib
import os
import re
import sqlite3
from pathlib import Path

# Tesseract 路徑設定（Windows 預設安裝位置）
TESSERACT_DIR = r"C:\Program Files\Tesseract-OCR"
if os.path.isdir(TESSERACT_DIR):
    os.environ["PATH"] += os.pathsep + TESSERACT_DIR
    os.environ["TESSDATA_PREFIX"] = os.path.join(TESSERACT_DIR, "tessdata")

import pymupdf  # PyMuPDF

DB_PATH = Path("knowledge.db")
PDF_DIR = Path("pdfs")
MIN_PARA_READABLE = 0.6  # 可讀字元比例低於此值 → 待確認（rejected_chunks）

READABLE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9，。、；：！？（）()《》\s.,:;%\-]")


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY,
        filename TEXT NOT NULL,
        file_hash TEXT NOT NULL UNIQUE,
        doc_type TEXT,
        imported_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS chunks (
        id INTEGER PRIMARY KEY,
        document_id INTEGER NOT NULL REFERENCES documents(id),
        page_no INTEGER NOT NULL,
        seq INTEGER NOT NULL,
        text TEXT NOT NULL
    );
    CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
        text, content='chunks', content_rowid='id', tokenize='trigram'
    );
    CREATE TABLE IF NOT EXISTS rejected_chunks (
        id INTEGER PRIMARY KEY,
        document_id INTEGER NOT NULL REFERENCES documents(id),
        page_no INTEGER NOT NULL,
        seq INTEGER NOT NULL,
        text TEXT NOT NULL,
        readable_ratio REAL NOT NULL
    );
    """)
    conn.commit()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def readable_ratio(text: str) -> float:
    if not text:
        return 0.0
    return sum(1 for ch in text if READABLE.match(ch)) / len(text)


def page_text(page) -> str:
    text = page.get_text()
    if readable_ratio(text) >= 0.7:
        return text
    # 文字層不可讀，改用 OCR（需要 Tesseract 與 chi_tra 語言包）
    try:
        tp = page.get_textpage_ocr(language="chi_tra+eng", dpi=300, full=True)
        return page.get_text(textpage=tp)
    except Exception as e:
        print(f"  [警告] 第 {page.number + 1} 頁 OCR 失敗：{e}")
        return ""


def split_long(text: str, max_len: int = 300) -> list[str]:
    """先依句號切；仍超過 max_len 的段落，再依空白或字數強制切開。"""
    if len(text) <= max_len:
        return [text]

    sentences = re.split(r"(?<=[。！？!?])", text)
    coarse, buf = [], ""
    for s in sentences:
        if not s.strip():
            continue
        if buf and len(buf) + len(s) > max_len:
            coarse.append(buf.strip())
            buf = s
        else:
            buf += s
    if buf.strip():
        coarse.append(buf.strip())

    final = []
    for part in coarse:
        while len(part) > max_len:
            cut = part.rfind(" ", 0, max_len)
            if cut <= 0:
                cut = max_len
            final.append(part[:cut].strip())
            part = part[cut:].strip()
        if part:
            final.append(part)
    return final


def split_paragraphs(page_text_str: str) -> list[str]:
    paragraphs, buf = [], []
    for line in page_text_str.splitlines():
        line = line.strip()
        if not line:
            if buf:
                paragraphs.append(" ".join(buf))
                buf = []
        else:
            buf.append(line)
    if buf:
        paragraphs.append(" ".join(buf))
    return [s for p in paragraphs for s in split_long(p) if len(s) > 1]


def import_pdf(conn: sqlite3.Connection, path: Path, doc_type: str = "其他") -> None:
    digest = file_sha256(path)
    if conn.execute("SELECT 1 FROM documents WHERE file_hash = ?", (digest,)).fetchone():
        print(f"[跳過] 已匯入過：{path.name}")
        return

    cur = conn.execute(
        "INSERT INTO documents (filename, file_hash, doc_type) VALUES (?, ?, ?)",
        (path.name, digest, doc_type),
    )
    doc_id = cur.lastrowid

    kept, rejected = 0, 0
    with pymupdf.open(path) as pdf:
        for page in pdf:
            for seq, para in enumerate(split_paragraphs(page_text(page)), start=1):
                r = readable_ratio(para)
                if r >= MIN_PARA_READABLE:
                    cur = conn.execute(
                        "INSERT INTO chunks (document_id, page_no, seq, text) VALUES (?, ?, ?, ?)",
                        (doc_id, page.number + 1, seq, para),
                    )
                    conn.execute(
                        "INSERT INTO chunks_fts (rowid, text) VALUES (?, ?)",
                        (cur.lastrowid, para),
                    )
                    kept += 1
                else:
                    conn.execute(
                        "INSERT INTO rejected_chunks (document_id, page_no, seq, text, readable_ratio) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (doc_id, page.number + 1, seq, para, round(r, 3)),
                    )
                    rejected += 1
    conn.commit()
    print(f"[完成] {path.name}：保留 {kept} 段，待確認 {rejected} 段")


DOC_TYPE_RULES = [
    ("DASYURID", "分類與生態"),
    ("Denisovans", "古人類論文"),
    ("Medicine of Australian Mammals", "獸醫"),
    ("LightGBM", "研究報告"),
    ("三件式", "工具手冊"),
    ("Python與AI", "課程講義"),
    ("AI", "研究報告"),
]

def guess_type(filename: str) -> str:
    for keyword, doc_type in DOC_TYPE_RULES:
        if keyword in filename:
            return doc_type
    return "其他"


def retag_all(conn: sqlite3.Connection) -> None:
    """依檔名重新標記所有文件，規則改了也能套用到舊資料。"""
    rows = conn.execute("SELECT id, filename FROM documents").fetchall()
    for doc_id, filename in rows:
        conn.execute("UPDATE documents SET doc_type = ? WHERE id = ?", (guess_type(filename), doc_id))
    conn.commit()


def main() -> None:
    from ingest_assets import ingest_document

    PDF_DIR.mkdir(exist_ok=True)
    pdfs = sorted(PDF_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"請把 PDF 放進 {PDF_DIR.resolve()} 後再執行。")
        return

    with sqlite3.connect(DB_PATH) as conn:
        init_db(conn)
        for path in pdfs:
            import_pdf(conn, path, guess_type(path.name))
            ingest_document(conn, path)
        retag_all(conn)
    print(f"資料庫位置：{DB_PATH.resolve()}")


if __name__ == "__main__":
    main()