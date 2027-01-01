"""假的程式代理人：照 Claude Code 鉤子的格式回報，不叫模型。
用法：python3 fake_agent.py <對話編號> <做幾秒> [ask]"""
import json
import subprocess
import sys
import time
sys.stdout.reconfigure(encoding="utf-8")   # Windows 預設不是 UTF-8
session, seconds = sys.argv[1], float(sys.argv[2])


def hook(event):
    data = json.dumps({"hook_event_name": event, "session_id": session})
    subprocess.run([sys.executable, "herd.py", "hook"], input=data, text=True)


hook("UserPromptSubmit")
print("做事中……")
time.sleep(seconds)
if "ask" in sys.argv:
    print("Do you want to proceed?")
    print("❯ 1. Yes")
    time.sleep(30)
hook("Stop")
print("做完了")
