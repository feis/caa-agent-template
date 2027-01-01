"""herd.py：管好幾個程式代理人的小工具（教學版）。

分頁交給 tmux，這支程式只負責開分頁、看狀態、等待、派工、還原。
用法：python3 herd.py <指令> [參數]，指令見最底下的 COMMANDS。
"""
import json
import os
import subprocess
import sys
import time

SESSION = "herd"                      # 所有分頁都開在這個 tmux 工作階段裡


def tmux(*args):
    """跑一道 tmux 指令，回傳它印出來的字。"""
    r = subprocess.run(["tmux", *args], capture_output=True, encoding="utf-8")
    return r.stdout


def has_session():
    return subprocess.run(["tmux", "has-session", "-t", "=" + SESSION],
                          capture_output=True).returncode == 0


def panes():
    """列出所有分頁：{名字: 分頁編號}。"""
    if not has_session():
        return {}
    out = tmux("list-panes", "-s", "-t", SESSION, "-F",
               "#{window_name}\t#{pane_id}")
    return dict(line.split("\t") for line in out.splitlines())


def target(name):
    """名字換成分頁編號。名字要完全一樣，找不到就停下來，免得送錯分頁。"""
    if name not in panes():
        sys.exit(f"(herd) 找不到分頁 {name}，用 list 看看有哪些")
    return panes()[name]


def cmd_new(name, *command):
    """開一個新分頁。沒給指令就開一個 shell。"""
    if name in panes():
        sys.exit(f"(herd) 已經有叫 {name} 的分頁了，換個名字")
    command = list(command) or (["bash", "+O", "checkwinsize"] if os.name == "nt" else [os.environ.get("SHELL", "bash")])
    if has_session():
        how = ["new-window", "-d", "-t", SESSION]
    else:
        how = ["new-session", "-d", "-s", SESSION]
    tmux(*how, "-n", name, "-c", os.getcwd(), *command)
    if name not in panes():
        sys.exit(f"(herd) {name} 一開就結束了：開一個 shell 分頁，在裡面打同一道指令看錯誤")
    print(f"(herd) 開好分頁 {name}，要看它就打 tmux attach -t {SESSION}")


def screen(name, lines=30):
    """分頁畫面的最後幾行（去掉底下的空白行）。"""
    text = tmux("capture-pane", "-p", "-t", target(name), "-S", f"-{lines}")
    return "\n".join(text.rstrip().splitlines()[-lines:])


def cmd_names():
    """列出所有分頁的名字。"""
    for name in panes():
        print(name)


def cmd_read(name, lines="30"):
    """印出分頁畫面的最後幾行。"""
    print(screen(name, int(lines)).rstrip())


def cmd_send(name, text):
    """打字給分頁：先送文字，隔一下再按 Enter，免得 Enter 被當成貼上的一部分。"""
    to = target(name)
    tmux("send-keys", "-t", to, "-l", "--", text)  # -- 之後一律當文字，「- 」開頭也送得出去
    time.sleep(0.5)
    tmux("send-keys", "-t", to, "Enter")


COMMANDS = {
    "new": cmd_new,
    "list": cmd_names,
    "read": cmd_read,
    "send": cmd_send,
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("用法：python3 herd.py " + "|".join(COMMANDS) + " ...")
        sys.exit(1)
    for out in (sys.stdout, sys.stderr): out.reconfigure(encoding="utf-8")   # Windows 預設不是 UTF-8
    args = sys.argv[2:]
    COMMANDS[sys.argv[1]](*args)
