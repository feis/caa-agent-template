"""第 5 章示範用：在 demo/ 裡做出三份日誌，每份 200 行。

    python3 make_logs.py

每份在 2026-12-10 有一筆 ERROR。payments.log 另外在 2026-12-09 有一筆舊的 ERROR，
用來演「交辦沒寫條件」的錯誤示範。
"""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")   # Windows 預設不是 UTF-8
ERRORS = {
    "orders.log": (137, "ERROR 訂單 0137 寫入資料庫逾時"),
    "payments.log": (162, "ERROR 付款 0162 信用卡授權被拒"),
    "shipping.log": (88, "ERROR 出貨 0088 地址欄位是空的"),
}

os.makedirs("demo", exist_ok=True)
for name, (bad, error) in ERRORS.items():
    lines = []
    for i in range(1, 201):
        day = "2026-12-09" if i <= 50 else "2026-12-10"
        clock = f"{8 + i // 60:02d}:{i % 60:02d}:00"
        text = f"INFO 第 {i:04d} 筆處理完成"
        if i == bad:
            text = error
        if name == "payments.log" and i == 12:
            text = "ERROR 付款 0012 連線被重設"
        lines.append(f"{day} {clock} {text}")
    with open(os.path.join("demo", name), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
print("(程式) demo/ 裡有 " + "、".join(ERRORS) + "，各 200 行")
