"""假的程式代理人：一開就停在權限確認框。"""
import sys; sys.stdout.reconfigure(encoding="utf-8")   # Windows 預設不是 UTF-8
print(" Do you want to proceed?\n ❯ 1. Yes\n   2. No")
input()
