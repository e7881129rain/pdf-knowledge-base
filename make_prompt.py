import sqlite3
import sys
from pathlib import Path

from search import search, DB_PATH

MAX_CHUNKS = 15
MAX_CHARS = 6000

INSTRUCTIONS = """你是一位研究助理。請根據下方「參考段落」整理重點，規則如下：
1. 只使用參考段落中的資訊，不要加入段落以外的知識。
2. 每個重點後面標註出處，格式為（檔名，第 X 頁）。
3. 段落中的數字、表格內容可能是 OCR 辨識結果，請在結尾列出「需人工核對」的數字。
4. 若參考段落與主題無關或資訊不足，請直接說明，不要猜測。

請用以下格式輸出：
## 主題摘要（3 到 5 句）
## 重點條列（每點附出處）
## 需人工核對的數字或表格
"""


def build_prompt(keyword: str) -> str:
    conn = sqlite3.connect(DB_PATH)
    rows = search(conn, keyword, limit=MAX_CHUNKS)
    conn.close()

    if not rows:
        return f"找不到關鍵字「{keyword}」的相關段落。"

    blocks, total = [], 0
    for filename, page_no, text in rows:
        block = f"[{filename}，第 {page_no} 頁]\n{text}"
        if total + len(block) > MAX_CHARS:
            break
        blocks.append(block)
        total += len(block)

    refs = "\n\n".join(blocks)
    return f"{INSTRUCTIONS}\n主題：{keyword}\n\n參考段落：\n{refs}\n"


def main() -> None:
    if len(sys.argv) < 2:
        print("用法：python make_prompt.py 關鍵字")
        return

    keyword = sys.argv[1]
    prompt = build_prompt(keyword)
    out = Path(f"prompt_{keyword}.txt")
    out.write_text(prompt, encoding="utf-8")
    print(f"已產生提示詞：{out.resolve()}")
    print(f"字數約 {len(prompt)} 字")


if __name__ == "__main__":
    main()