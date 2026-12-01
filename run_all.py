import subprocess
import sys

PY = sys.executable

STEPS = [
    [PY, "pdf_ingest.py"],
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
