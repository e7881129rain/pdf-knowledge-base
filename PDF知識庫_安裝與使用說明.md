# PDF 知識庫：安裝與使用說明

本工具可以把 PDF 文件（文獻、講義、報告、掃描檔）匯入到本機資料庫，然後用關鍵字搜尋，並產生報告草稿與提示詞，方便交給 LLM 整理。所有資料都存在你自己的電腦上。

---

## 〇、先看這裡：資料夾規則

本工具的所有檔案必須放在**同一個資料夾**，這個資料夾稱為「專案資料夾」，例如 `D:\PDF資料庫建立`。

專案資料夾裡應該有：
- 所有 `.py` 程式檔
- `start_kb.bat`（雙擊啟動用）
- `pdf-env` 資料夾（虛擬環境，**必須建在這個資料夾裡**）
- `knowledge.db`、`pdfs`、`output`、`keywords.txt`（會自動產生或由你建立）

**重要**：不能把 `pdf-env` 建在別的資料夾，否則雙擊啟動時會找不到。整個資料夾可以搬到任何位置，但搬家後要確認 `pdf-env` 也在裡面。

---

## 一、環境需求

- Windows 10 或 11（64 位元）
- Python 3.12（建議版本）
- 約 1 GB 可用磁碟空間（Tesseract 與語言包）

---

## 二、安裝步驟

### 第 1 步：安裝 Python

1. 到 https://www.python.org/downloads/ 下載 Python 3.12。
2. 安裝時**務必勾選「Add python.exe to PATH」**。
3. 安裝完成後，開啟 PowerShell 執行確認：

```powershell
python --version
```

輸出應該是 `Python 3.12.x`。

### 第 2 步：在專案資料夾建立虛擬環境

1. 開啟專案資料夾，在空白處按住 `Shift` 點右鍵，選「在終端機中開啟」或「在 PowerShell 中開啟」。
2. 依序執行：

```powershell
python -m venv pdf-env
.\pdf-env\Scripts\Activate.ps1
```

**如果出現「無法載入，因為這個系統上已停用指令碼執行」的錯誤**，先執行下面這行，再重新啟動虛擬環境：

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

啟動成功後，命令列開頭會出現 `(pdf-env)`。

### 第 3 步：安裝 Python 套件

在 `(pdf-env)` 狀態下執行：

```powershell
pip install streamlit pymupdf pdfplumber pypdf
```

確認安裝成功：

```powershell
python -c "import streamlit, pymupdf, pdfplumber, pypdf; print('OK')"
```

看到 `OK` 即代表完成。

### 第 4 步：安裝 Tesseract OCR（含繁體中文）

掃描檔（沒有文字層的 PDF）需要 OCR 才能讀取內容。

**方法一：用 winget 安裝**

```powershell
winget install UB-Mannheim.TesseractOCR --source winget
```

**方法二：用安裝程式**

到 https://github.com/UB-Mannheim/tesseract/wiki 下載 Windows 安裝程式。安裝時，在元件選擇畫面展開 **Additional language data**，勾選 **Chinese (Traditional)**。

安裝完成後，確認繁體中文語言包已安裝：

```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs
```

輸出裡必須有 `chi_tra`。如果沒有，請用方法二重新安裝並勾選。

> 程式會自動設定 Tesseract 路徑（預設安裝位置 `C:\Program Files\Tesseract-OCR`）。如果你安裝在其他位置，需要修改 `pdf_ingest.py` 最上方的 `TESSERACT_DIR`。

---

## 三、資料夾結構

```
專案資料夾\
├── pdf-env\            ← 虛擬環境（必須在這裡，不要刪除）
├── start_kb.bat        ← 雙擊啟動網頁
├── app.py              ← 網頁介面
├── kb.py               ← 命令列工具
├── pdf_ingest.py       ← 匯入 PDF
├── search.py           ← 搜尋
├── make_prompt.py      ← 產生提示詞
├── batch_report.py     ← 報告草稿
├── keywords.txt        ← 關鍵字清單（每行一個）
├── knowledge.db        ← 資料庫（自動產生）
├── pdfs\               ← 原始 PDF 放這裡
└── output\             ← 產生的報告與提示詞
```

---

## 四、日常操作

### 方法一：雙擊啟動（建議）

1. 確認 `start_kb.bat` 和 `app.py`、`pdf-env` 放在同一個資料夾。
2. 雙擊 `start_kb.bat`。
3. 出現黑色視窗後，瀏覽器會自動開啟網頁；如果沒有，手動輸入 `http://localhost:8501`。
4. 使用完畢，回到黑色視窗按 `Ctrl + C`，或直接關閉視窗。

**注意**：黑色視窗要保持開著，關掉視窗，網頁就會停止運作。

**`start_kb.bat` 的內容**（如果需要重建，用記事本建立並存成 `start_kb.bat`，存檔類型選「所有檔案」）：

```bat
@echo off
cd /d "%~dp0"
call pdf-env\Scripts\activate.bat
streamlit run app.py
```

如果雙擊後黑色視窗立刻消失，代表出錯了。改在 PowerShell 執行 `.\start_kb.bat`，把錯誤訊息保留在畫面上。

**如果出現埠被占用的訊息**：代表之前的服務還在執行，回到舊的黑色視窗按 `Ctrl + C`，或關掉它，再重新啟動。

### 方法二：PowerShell 啟動

```powershell
cd 專案資料夾路徑
.\pdf-env\Scripts\Activate.ps1
streamlit run .\app.py
```

### 方法三：命令列工具

```powershell
python .\kb.py status          # 查看資料庫狀態
python .\kb.py add             # 匯入 pdfs 資料夾的新文件
python .\kb.py search 關鍵字    # 搜尋
python .\kb.py report          # 依 keywords.txt 產生報告草稿
```

使用前要先啟動虛擬環境：`.\pdf-env\Scripts\Activate.ps1`。

---

## 五、操作流程建議

1. 把新的 PDF 放進 `pdfs` 資料夾（或在網頁上直接上傳）。
2. 執行 `kb.py add`，或在網頁匯入。
3. 用搜尋確認內容是否正確。
4. 編輯 `keywords.txt`，執行 `kb.py report`，產生報告草稿。
5. 把 `output` 裡的提示詞貼給 LLM，取得摘要後，對照原文核對。

---

## 六、注意事項

### 資料品質
- **OCR 結果可能有誤**：掃描檔的表格、數字、英文縮寫容易辨識錯誤，例如 `2623` 可能是 `2023`。引用數字前請對照原 PDF。
- **待確認段落**：可讀比例低於門檻的段落會被移到 `rejected_chunks`，不會出現在搜尋結果中。可以用 `kb.py status` 查看數量。
- **英文亂碼無法自動過濾**：有些由英文字母組成的亂碼目前會保留在資料庫中，搜尋結果裡若看到無意義的字串，請忽略。

### 修改規則後的重跑
- 只有在修改切分或過濾規則後，才需要刪除資料庫重跑：
  ```powershell
  Remove-Item .\knowledge.db
  python .\kb.py add
  ```
- 平常新增文件**不需要**刪除資料庫。已匯入的文件會自動跳過。

### 版權與分享
- 資料庫會存放 PDF 的全文。**只能分享你有權散布的文件**，例如期刊論文與付費文獻不應該轉交給他人。
- 分享資料庫或報告時，應保留出處資訊。

### 資料性質
- 「AI全球勞動市場」相關資料是**合成資料**，不是真實的官方統計。報告中的數字不能直接當成真實取代率或政策依據。

### 隱私
- 不要把含有個人資料、病歷或敏感資訊的 PDF 匯入資料庫再分享。

### 網路與安全
- 預設只允許你自己的電腦連線（`localhost`）。
- 若要讓同一個 Wi-Fi 的其他人使用，需要用以下指令啟動，並注意對方可以上傳檔案到你的電腦：
  ```powershell
  streamlit run .\app.py --server.address 0.0.0.0
  ```

---

## 七、分享給別人時

1. 把整個專案資料夾壓縮成 zip，**但不要包含 `pdf-env` 資料夾**（虛擬環境不能跨電腦使用）。
2. 對方解壓縮後，從第二部分的第 2 步開始，在新資料夾內重建 `pdf-env`。
3. 如果要分享資料庫，先確認你有權散布裡面的文件（見第六部分）。

---

## 八、常見問題

| 問題 | 解決方法 |
|------|----------|
| `無法辨識 'python'` | Python 安裝時沒有勾選 PATH，重新安裝並勾選。 |
| `無法載入…指令碼執行已停用` | 執行 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`。 |
| 雙擊 `.bat` 沒反應或立刻關閉 | 確認 `pdf-env` 和 `app.py` 與 `.bat` 在同一個資料夾；改用 PowerShell 執行看錯誤。 |
| 埠 8501 被占用 | 關掉之前的黑色視窗，或在該視窗按 `Ctrl + C`。 |
| 掃描檔顯示「OCR 失敗」 | Tesseract 未安裝，或沒有 `chi_tra` 語言包，依第二部分第 4 步檢查。 |
| 掃描檔顯示 0 段 | 可能已經匯入過（會被跳過），或 OCR 失敗；確認 Tesseract 正常後，刪除資料庫重跑。 |
| 搜尋 2 字的中文詞找不到 | 程式對 2 字詞會使用模糊比對，若仍找不到，請換一個更長的詞。 |
| 網頁打不開 | 確認黑色視窗還在執行，且網址是 `http://localhost:8501`。 |
| 搬移資料夾後無法啟動 | 確認 `pdf-env` 也一起搬過去；虛擬環境搬移後可能失效，需要刪除後重建。 |

---

## 九、備份

定期備份以下檔案即可保留所有資料：
- `knowledge.db`（資料庫）
- `pdfs` 資料夾（原始 PDF）
- `keywords.txt`
- `output` 資料夾（報告）
