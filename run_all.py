import subprocess
import sys

PY = sys.executable

STEPS = [
    [PY, "pdf_ingest.py"],
    # 手動表：重跑匯入會清掉它，所以每次都要補回
    [PY, "assets_db.py", "table", "21-ind-DASYURIDS", "11", "1",
     "Table 21.1 Reproductive strategies", "data/table_21_1.csv"],
    [PY, "regression_check.py"],
]


def main() -> None:
    for cmd in STEPS:
        print(f"\n>>> {' '.join(cmd)}")
        result = subprocess.run(cmd)
        if result.returncode != 0:
            print("\n[停止] 此步驟失敗，請看上面的錯誤訊息。")
            sys.exit(result.returncode)
    print("\n全部完成，回歸測試通過。")


if __name__ == "__main__":
    main()