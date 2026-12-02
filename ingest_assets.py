import csv
import re
import json
from pathlib import Path

import pdfplumber
import pymupdf

from assets_db import SCHEMA

IMG_DIR = Path("images")
TABLE_DIR = Path("data")
LOG_DIR = Path("logs")
LOG_FILE = LOG_DIR / "asset_log.txt"
DPI = 250
PAD = 8
GAP = 60
TEXT_MARGIN = 10
MANUAL_TABLES_FILE = Path("manual_tables.json")

FIG_RE = re.compile(r"^\s*(?:Fig\.|Figure)\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
TABLE_RE = re.compile(r"^\s*Table\s+(\d+(?:\.\d+)?)", re.IGNORECASE)
TBODY_RE = re.compile(r"^\s*Table\s+\d+(?:\.\d+)?\s+(?![a-z]{1,4}\))[a-z]")
BODY_RE = re.compile(r"^\s*(?:Fig\.|Figure)\s*\d+(?:\.\d+)?\s+(?![a-z]{1,4}\))[a-z]")

def safe(text: str) -> str:
    return re.sub(r"[^\w\-]+", "_", text)


def extend_caption(page, cap_rect, cap_text, max_gap=8):
    """把圖說下方緊接著的文字區塊（同一欄、間距很近）接到圖說後面。"""
    text = cap_text
    for b in sorted(page.get_text("blocks"), key=lambda b: b[1]):
        r = pymupdf.Rect(b[:4])
        if r.y0 < cap_rect.y1 - 1:      # 圖說上方或同一行，略過
            continue
        if r.y0 - cap_rect.y1 > max_gap:  # 間距太大，表示已經不是圖說
            break
        if r.x1 < cap_rect.x0 - 10 or r.x0 > cap_rect.x1 + 10:  # 不同欄
            continue
        t = b[4].strip()
        if re.fullmatch(r"\d{1,4}", t):   # 純數字是頁碼，略過
            continue
        if not t or FIG_RE.match(t) or TABLE_RE.match(t) or BODY_RE.match(t):
            break                         # 遇到新的圖表或正文就停止
        text += " " + t.replace("\n", " ")
        cap_rect = cap_rect | r
    return text


def caption_blocks(page, regex):
    out = []
    for b in page.get_text("blocks"):
        text = b[4].strip()
        m = regex.match(text)
        if m and len(text) < 600 and not BODY_RE.match(text):
            rect = pymupdf.Rect(b[:4])
            full_text = extend_caption(page, rect, text)
            out.append((rect, m.group(1), full_text))
    return out


def graphic_rects(page):
    rects = [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
    rects += [pymupdf.Rect(d["rect"]) for d in page.get_drawings()]
    keep = []
    w, h = page.rect.width, page.rect.height
    for r in rects:
        if r.is_empty:
            continue
        if r.width > w * 0.9 and r.height > h * 0.9:
            continue
        keep.append(r)
    return keep


def figure_region(page, cap):
    """圖說附近的圖形合併成一個範圍；找不到則回傳 None。"""
    page_rect = page.rect
    cands = []
    #-----------欄位檢查------------------
    for r in graphic_rects(page):
        # 排除頁面外的殘留物件與整頁底圖
        if r.y1 < 0 or r.y0 > page_rect.height:
            continue
        if r.width > page_rect.width * 0.95 and r.height > page_rect.height * 0.95:
            continue
        # 只取與圖說同一欄（水平範圍有重疊）的圖形
        if r.x1 < cap.x0 - 10 or r.x0 > cap.x1 + 10:
            continue
        # 垂直範圍在圖說上下 GAP 內即視為同一張圖
        if r.y1 >= cap.y0 - GAP and r.y0 <= cap.y1 + GAP:
            cands.append(r)
      #-----------欄位檢查------------------
              
    if not cands:
        return None
    region = cands[0]
    for r in cands[1:]:
        region |= r
    # 把相鄰的文字區塊（座標軸標籤等）納入
    for b in page.get_text("blocks"):
        br = pymupdf.Rect(b[:4])
        if br.intersects(region) and not FIG_RE.match(b[4]) and len(b[4].strip()) < 200:
            region |= br
    return region + (-PAD, -PAD, PAD, PAD)


def clean(cell) -> str:
    return "" if cell is None else " ".join(cell.split())


def has_content(table) -> bool:
    return any(clean(c) for row in table for c in row)

def table_ok(table) -> bool:
    rows = [[clean(c) for c in r] for r in table]
    rows = [r for r in rows if any(r)]
    if len(rows) < 2:
        return False
    if max(len(r) for r in rows) < 3:
        return False
    cells = [c for r in rows for c in r]
    if sum(1 for c in cells if not c) / len(cells) > 0.6:
        return False
    if sum(1 for c in cells if len(c) > 80) / len(cells) > 0.2:
        return False
    return True

def table_region(page, cap):
    """表格標題到下一段長正文之間的範圍（含標題與表格線）。"""
    page_rect = page.rect
    end = page_rect.height - 50  # 略過頁尾
    blocks = sorted(((pymupdf.Rect(b[:4]), b[4]) for b in page.get_text("blocks")), key=lambda x: x[0].y0)
    for br, text in blocks:
        if br.y0 <= cap.y1 or br.y0 >= end:
            continue
        if len(text.strip()) > 150:
            end = br.y0
            break
    region = pymupdf.Rect(cap)
    for br, _ in blocks:
        if cap.y1 < br.y0 < end:
            region |= br
    for d in page.get_drawings():
        r = pymupdf.Rect(d["rect"])
        if cap.y1 < r.y0 < end and r.width < page_rect.width * 0.95:
            region |= r
    return (region + (-PAD, -PAD, PAD, PAD)) & page_rect

def has_rotated_text(page) -> bool:
    for b in page.get_text("dict")["blocks"]:
        for line in b.get("lines", []):
            if abs(line["dir"][0]) < 0.9:
                return True
    return False

def apply_manual_tables(conn, doc_id: int, filename: str) -> int:
    """依 manual_tables.json 把手動整理的表格寫入資料庫，回傳寫入的數量。"""
    if not MANUAL_TABLES_FILE.exists():
        return 0
    items = json.loads(MANUAL_TABLES_FILE.read_text(encoding="utf-8"))
    count = 0
    for item in items:
        if item["filename"] != filename:
            continue
        csv_path = Path(item["csv"])
        if not csv_path.exists():
            continue
        with csv_path.open(encoding="utf-8-sig", newline="") as f:
            rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
        cur = conn.execute(
            "INSERT INTO doc_tables (document_id, page_no, table_no, title, csv_path) VALUES (?, ?, ?, ?, ?)",
            (doc_id, item["page"], item["table_no"], item["title"], str(csv_path)),
        )
        tid = cur.lastrowid
        header = rows[0]
        for r_no, r in enumerate(rows[1:], start=1):
            for c_no, value in enumerate(r):
                conn.execute(
                    "INSERT INTO table_cells (table_id, row_no, col_no, header, value) VALUES (?, ?, ?, ?, ?)",
                    (tid, r_no, c_no, header[c_no] if c_no < len(header) else "", value),
                )
        count += 1
    return count

def ingest_document(conn, pdf_path: Path, progress=None) -> None:
    conn.executescript(SCHEMA)
    IMG_DIR.mkdir(exist_ok=True)
    TABLE_DIR.mkdir(exist_ok=True)
    LOG_DIR.mkdir(exist_ok=True)

    row = conn.execute("SELECT id FROM documents WHERE filename = ?", (pdf_path.name,)).fetchone()
    if row is None:
        return
    doc_id = row[0]
    stem = safe(pdf_path.stem)[:60]

    # 清掉舊的自動抓取結果，重跑時不會重複
    conn.execute("DELETE FROM table_cells WHERE table_id IN (SELECT id FROM doc_tables WHERE document_id = ?)", (doc_id,))
    conn.execute("DELETE FROM doc_tables WHERE document_id = ?", (doc_id,))
    conn.execute("DELETE FROM doc_figures WHERE document_id = ?", (doc_id,))
    conn.execute("DELETE FROM doc_table_images WHERE document_id = ?", (doc_id,))

    log = [f"== {pdf_path.name}"]
    fig_count = table_count = table_img_count = 0

    doc = pymupdf.open(pdf_path)
    with pdfplumber.open(pdf_path) as plumber:
        for page in doc:
            page_no = page.number + 1
            if progress:
                progress(page_no, len(doc))
            # 圖
            for cap, num, text in caption_blocks(page, FIG_RE):
                region = figure_region(page, cap)
                if region is None:
                    log.append(f"第 {page_no} 頁 圖 {num}：找不到圖形範圍")
                    continue
                
                clip = (region + (-PAD, -PAD, PAD, PAD)) & page.rect
                if clip.is_empty or clip.width < 5 or clip.height < 5:
                    log.append(f"第 {page_no} 頁 圖 {num}：裁切範圍無效，已略過")
                    continue
                out = IMG_DIR / f"{stem}_fig{num.replace('.', '_')}_p{page_no:02d}.png"
                page.get_pixmap(clip=clip, dpi=DPI).save(out)
                
                conn.execute(
                    "INSERT INTO doc_figures (document_id, page_no, fig_no, caption, image_path) VALUES (?, ?, ?, ?, ?)",
                    (doc_id, page_no, num, text[:300], str(out)),
                )
                fig_count += 1

            # 表
            caps = [c for c in caption_blocks(page, TABLE_RE) if not TBODY_RE.match(c[2])]
            if not caps:
                continue
            table_rect, table_no, title = caps[0][0], caps[0][1], caps[0][2][:200]
            tables = [] if has_rotated_text(page) else [
                t for t in plumber.pages[page_no - 1].extract_tables() if has_content(t) and table_ok(t)
            ]
            if not tables:
                
                region = pymupdf.Rect(table_region(page, table_rect)) & page.rect
                if region.is_empty or region.width < 5 or region.height < 5:
                    log.append(f"第 {page_no} 頁 表 {table_no}：裁切範圍無效，已略過")
                    continue
                out = IMG_DIR / f"{stem}_table{table_no.replace('.', '_')}_p{page_no:02d}.png"
                page.get_pixmap(clip=region, dpi=DPI).save(out)
                
                conn.execute(
                    "INSERT INTO doc_table_images (document_id, page_no, table_no, title, image_path) VALUES (?, ?, ?, ?, ?)",
                    (doc_id, page_no, table_no, title, str(out)),
                )
                table_img_count += 1
                log.append(f"第 {page_no} 頁 表 {table_no}：無合格表格，改存圖片")
                continue
            
            for i, table in enumerate(tables, start=1):
                rows = [[clean(c) for c in r] for r in table]
                rows = [r for r in rows if any(r)]
                out = TABLE_DIR / f"{stem}_p{page_no:02d}_{i:02d}.csv"
                with out.open("w", encoding="utf-8-sig", newline="") as f:
                    csv.writer(f).writerows(rows)
                cur = conn.execute(
                    "INSERT INTO doc_tables (document_id, page_no, table_no, title, csv_path) VALUES (?, ?, ?, ?, ?)",
                    (doc_id, page_no, table_no, title, str(out)),
                )
                tid = cur.lastrowid
                header = rows[0]
                for r_no, r in enumerate(rows[1:], start=1):
                    for c_no, value in enumerate(r):
                        conn.execute(
                            "INSERT INTO table_cells (table_id, row_no, col_no, header, value) VALUES (?, ?, ?, ?, ?)",
                            (tid, r_no, c_no, header[c_no] if c_no < len(header) else "", value),
                        )
                table_count += 1
    
    table_count += apply_manual_tables(conn, doc_id, pdf_path.name)
    conn.commit()
    log.append(f"圖 {fig_count} 個，表 {table_count} 個，表格圖片 {table_img_count} 個")
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n\n")
    print(f"  [資產] 圖 {fig_count}、表 {table_count}")