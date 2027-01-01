"""dispatch_demo.py：讓助理把寫程式的事交給第一部分的 herd.py（第 13 章示範，不改 bot.py）。

跟 bot.py、herd.py 放在同一個資料夾，用法跟 bot.py 一樣：
    python3 dispatch_demo.py ask "請程式代理人在 notes 專案加一個 hello.py"
要先用 herd.py new 開好叫 coder 的分頁，裡面跑著程式代理人。
"""
import os, subprocess, sys
import bot                                # 同一個資料夾裡的 bot.py，工具表、核可都用它的

HERD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "herd.py")

def ask_coder(pane, task):
    """把寫程式的事交給 herd.py 管的一個程式代理人分頁，等它做完，拿回畫面最後幾行。

    pane: herd.py 的分頁名字，例如 coder
    task: 要它做的事，講清楚做完回報什麼
    """
    r = subprocess.run([sys.executable, HERD, "prompt", pane, task, "--wait"],   # 不經過 run_command 的白名單
                       stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=900)
    if r.returncode != 0 or f"(herd) {pane} blocked" in r.stdout:   # 2 卡住沒送、3 沒開始、1 等滿 10 分鐘，0 也可能卡在確認框
        return f"沒拿到做完的回報（結束碼 {r.returncode}），先讀畫面再決定，不要重送：{(r.stdout + r.stderr).strip()[-500:]}"
    return f"[回報] {pane}：{r.stdout.strip()[-2000:]}"

bot.TOOLS["ask_coder"] = ask_coder
bot.DANGER.add("ask_coder")               # 程式代理人改得了檔、跑得了指令，先問你（第 12 章）

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in bot.COMMANDS:
        sys.exit("用法：python3 dispatch_demo.py " + "|".join(bot.COMMANDS) + " ...")
    os.makedirs(bot.WORKSPACE, exist_ok=True)
    bot.COMMANDS[sys.argv[1]](*sys.argv[2:])
