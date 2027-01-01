"""假的 claude：不連模型，認得 --resume，開工與結束時自己叫鉤子（第 8 章）。

先打 python3 fake_claude.py install，再照它印的打一行 export，這個終端機的 claude 就是它。
"""
import json, os, pathlib, subprocess, sys, uuid

ME = pathlib.Path(__file__).resolve()                   # ~/agent/fake_claude.py
CHATS = pathlib.Path.home() / ".fake-claude"             # 對話存這裡，一段對話一個檔

def install():
    """在 ~/agent/bin 放一個叫 claude 的小檔，叫它就是叫這一支。"""
    folder, command = ME.parent / "bin", f'"{sys.executable}" "{ME}"'
    folder.mkdir(exist_ok=True)
    (folder / "claude").write_text(f'#!/bin/sh\nexec {command} "$@"\n', encoding="utf-8", newline="\n")
    (folder / "claude").chmod(0o755)
    if os.name == "nt":                                  # Windows 的分頁認的是 .cmd
        (folder / "claude.cmd").write_text(f"@{command} %*\n", encoding="mbcs")
    print("裝好了，接著打：export PATH=~/agent/bin:$PATH")

def hook(event):
    data = {"hook_event_name": event, "session_id": chat.name, "cwd": os.getcwd()}
    subprocess.run([sys.executable, str(ME.parent / "herd.py"), "hook"], input=json.dumps(data), encoding="utf-8")

if __name__ == "__main__":
    for s in (sys.stdin, sys.stdout): s.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["install"]:
        sys.exit(install())
    CHATS.mkdir(exist_ok=True)
    resume = sys.argv[1:2] == ["--resume"]
    chat = CHATS / (sys.argv[2] if resume else str(uuid.uuid4()))
    if resume and not chat.exists():
        sys.exit(f"找不到對話 {chat.name}")
    if resume:
        print(f"（接回對話 {chat.name}）\n" + chat.read_text(encoding="utf-8"), end="")
    chat.touch()
    hook("SessionStart")
    while (line := input("> ")) != "/exit":
        print("收到：" + line)
        with open(chat, "a", encoding="utf-8") as f:
            f.write(f"> {line}\n收到：{line}\n")
    hook("SessionEnd")
