import csv
import os
from datetime import datetime
from pathlib import Path

OUTPUT_DIR = Path("output")


def _rel(path: str, base: Path) -> str:
    """從 output 資料夾算出相對路徑，使用 / 讓 Markdown 通用。"""
    return Path(os.path.relpath(Path(path).resolve(), base.resolve())).as_posix()


def _md_table(csv_path: str) -> str:
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return ""
    rows = [[c.replace("|", "\\|").replace("\n", " ") for c in r] for r in rows]
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def export_document(conn, doc_id: int, out_dir: Path = OUTPUT_DIR) -> Path:
    out_dir.mkdir(exist_ok=True)
    filename, doc_type = conn.execute(
        "SELECT filename, doc_type FROM documents WHERE id = ?", (doc_id,)
    ).fetchone()


    lines = [
        "---",
        f"source: {filename}",
        f"doc_type: {doc_type or ''}",
        f"exported: {datetime.now():%Y-%m-%d %H:%M}",
        "note: 本檔由程式自動產生，數字與表格請對照原 PDF 核對",
        "---",
        "",
        f"# {Path(filename).stem}",
        "",
    ]

    figs = conn.execute(
        "SELECT page_no, fig_no, caption, image_path FROM doc_figures "
        "WHERE document_id = ? ORDER BY page_no", (doc_id,),
    ).fetchall()
    if figs:
        lines += ["## 圖", ""]
        for page, fig_no, caption, path in figs:
            lines += [
                f"### 圖 {fig_no}（第 {page} 頁）", "",
                f"![圖 {fig_no}]({_rel(path, out_dir)})", "",
                f"> {caption}", "",
            ]

    timgs = conn.execute(
        "SELECT page_no, table_no, title, image_path FROM doc_table_images "
        "WHERE document_id = ? ORDER BY page_no", (doc_id,),
    ).fetchall()
    if timgs:
        lines += ["## 表格（圖片）", ""]
        for page, table_no, title, path in timgs:

            lines += [
                f"### 表 {table_no}（第 {page} 頁）", "",
                f"![表 {table_no}]({_rel(path, out_dir)})", "",
                f"> {title}", "",
            ]

    tables = conn.execute(
        "SELECT page_no, table_no, title, csv_path FROM doc_tables "
        "WHERE document_id = ? ORDER BY page_no", (doc_id,),
    ).fetchall()
    if tables:
        lines += ["## 表格（資料）", ""]
        for page, table_no, title, csv_path in tables:
            lines += [f"### 表 {table_no}（第 {page} 頁）", "", title, ""]
            if Path(csv_path).exists():
                lines += [_md_table(csv_path), ""]

    chunks = conn.execute(
        "SELECT page_no, text FROM chunks WHERE document_id = ? ORDER BY page_no, rowid",
        (doc_id,),
    ).fetchall()
    if chunks:
        lines += ["## 正文", ""]
        current = None
        for page, text in chunks:
            if page != current:
                lines += ["", f"### 第 {page} 頁", ""]
                current = page
            lines += [text, ""]

    out_path = out_dir / f"{Path(filename).stem}.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")

    return out_path