"""假的程式代理人：不叫模型，收到一句話就假裝做 3 秒，再回報。"""
import subprocess, sys, time
sys.stdout.reconfigure(encoding="utf-8")   # Windows 預設不是 UTF-8
def report(state):
    subprocess.run([sys.executable, "herd.py", "report", state])

report("idle")
while True:
    line = input("> ")
    report("working")
    print("收到：" + line)
    time.sleep(3)
    print(f"[回報] {sys.argv[1]}：做完了")
    report("done")
