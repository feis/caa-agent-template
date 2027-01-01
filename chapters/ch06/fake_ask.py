"""假的程式代理人：收到一句話，做到一半停在權限確認框。"""
import subprocess, sys, time
sys.stdout.reconfigure(encoding="utf-8")   # Windows 預設不是 UTF-8
def report(state):
    subprocess.run([sys.executable, "herd.py", "report", state])

report("idle")
line = input("> ")
report("working")
print("收到：" + line)
time.sleep(2)
print(" Do you want to proceed?\n ❯ 1. Yes\n   2. No")
input()
