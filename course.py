"""課程的小幫手：Mac、Windows、Linux 打同一行指令。

用法（在 ~/agent 裡打）：
    python3 course.py setup        設定金鑰、網址、型號，寫好 OpenCode 的設定
    python3 course.py copy ch03    把第 3 章的程式拷進 ~/agent（同名的會蓋掉）
    python3 course.py update       抓最新的課程檔，你自己的程式、助理資料夾和金鑰都不動
    python3 course.py hooks        寫好 Claude Code 的鉤子與 OpenCode 的外掛（第 3 章）
    python3 course.py check        檢查這台電腦缺什麼
    python3 course.py autostart on 登入電腦就自動開助理（第 14 章），off 取消，status 看有沒有登記
    python3 course.py pack         把 ~/agent 打包成 agent.zip，帶回家用
    python3 course.py unpack 檔名   解開帶回來的 agent.zip

只用 Python 內建的功能，不必另外裝套件。金鑰不會印在畫面上。
"""
import getpass, http.client, io, json, os, plistlib, shutil, subprocess, sys, time, urllib.error, urllib.request, zipfile
from pathlib import Path
from xml.sax.saxutils import escape

AGENT = Path(__file__).resolve().parent         # 這支程式所在的資料夾，就是 ~/agent
CONF = Path.home() / ".config" / "caa"          # 金鑰與設定放這裡，三個系統都一樣
KEY = CONF / "key"
SETTINGS = CONF / "settings.json"
GOOGLE = "https://generativelanguage.googleapis.com/v1beta/openai"
MODEL = "gemini-3.5-flash-lite"
LATEST = "https://github.com/feis/caa-agent-template/archive/refs/heads/main.zip"   # 最新的課程檔
COURSE = {"chapters", ".devcontainer", ".gitignore", "README.md", "course.py"}       # update 只換這幾樣
EVENTS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse",
          "Notification", "Stop", "SessionEnd"]


def ask(prompt, default):
    answer = input(f"{prompt}（直接按 Enter 用 {default}）：").strip()
    return answer or default


def cmd_setup():
    """問三個值，寫進 ~/.config/caa，再寫好 OpenCode 的設定檔。"""
    CONF.mkdir(parents=True, exist_ok=True)
    key = getpass.getpass("貼上金鑰（畫面不會顯示），按 Enter：").strip()
    if len(key.split()) > 1:
        sys.exit("(course) 這不像一把金鑰，只複製金鑰那一串，重打一次")
    if key:
        KEY.write_text(key + "\n", encoding="utf-8")
        if os.name != "nt":
            KEY.chmod(0o600)                        # Mac、Linux：只有自己讀得到
    elif not KEY.exists():
        sys.exit("(course) 沒有貼金鑰，也還沒有金鑰檔，重打一次")
    base_url = ask("網址", GOOGLE).rstrip("/")   # 結尾多一個斜線，bot.py 接 /chat/completions 會變兩個
    model = ask("型號", MODEL)
    SETTINGS.write_text(json.dumps({"base_url": base_url, "model": model}, indent=2) + "\n",
                        encoding="utf-8")
    opencode = {
        "$schema": "https://opencode.ai/config.json",
        "model": "course/default",
        "providers": {"course": {
            "name": "課程設定的模型",
            "package": "@opencode/ai/providers/openai-compatible",
            "settings": {"baseURL": base_url, "apiKey": "{file:" + KEY.as_posix() + "}"},
            "models": {"default": {"modelID": model}},
        }},
        "permissions": [                            # 改檔、跑指令、碰 agent 外面的檔，先問你
            {"action": "edit", "resource": "*", "effect": "ask"},
            {"action": "shell", "resource": "*", "effect": "ask"},
            {"action": "external_directory", "resource": "*", "effect": "ask"},
        ],
    }
    (AGENT / "opencode.json").write_text(json.dumps(opencode, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    claude = AGENT / ".claude" / "settings.json"    # Claude Code 也一樣，改檔前先問你（第 3 章的 hooks 會加上鉤子）
    if not claude.exists():
        claude.parent.mkdir(exist_ok=True)
        claude.write_text(json.dumps({"permissions": {"defaultMode": "default"}}, indent=2) + "\n", encoding="utf-8")
    print(f"(course) 金鑰寫在 {KEY}，網址與型號寫在 {SETTINGS}，OpenCode 設定寫好了")


def cmd_copy(chapter):
    """把 chapters/chNN 底下的檔拷到 ~/agent，取代 cp ~/agent/chapters/chNN/* ~/agent/。"""
    src = AGENT / "chapters" / chapter
    if not src.is_dir():
        sys.exit(f"(course) 找不到 {src}，章節要寫成 ch03 這種樣子")
    for f in sorted(src.iterdir()):
        if f.is_file():
            shutil.copy2(f, AGENT / f.name)
            print(f"(course) {f.name}")


def cmd_update():
    """抓最新的課程檔，只換 COURSE 那幾樣。被換掉的舊檔留一份在 old-course，改過 chapters 也找得回來。"""
    new = {}
    try:                                            # 全部抓好、讀得出來，才開始換
        with urllib.request.urlopen(LATEST, timeout=60) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        for name in z.namelist():
            rel = name.partition("/")[2]            # 最外面那層資料夾是 GitHub 加的，拿掉
            if not name.endswith("/") and rel.split("/")[0] in COURSE and ".." not in Path(rel).parts:
                new[rel] = z.read(name)
    except (OSError, http.client.HTTPException, zipfile.BadZipFile) as e:
        sys.exit(f"(course) 抓不到最新的課程檔，什麼都沒換，等一下再試：{e}")
    if "course.py" not in new or not any(rel.startswith("chapters/") for rel in new):
        sys.exit("(course) 抓下來的檔不完整，什麼都沒換，等一下再試")
    old = AGENT / "old-course" / time.strftime("%Y%m%d-%H%M%S")
    count = 0
    for rel in sorted(new, key=lambda rel: (rel == "course.py", rel)):   # course.py 最後換，中途斷了還能重打
        f = AGENT / rel
        if f.exists():
            if f.read_bytes().replace(b"\r\n", b"\n") == new[rel].replace(b"\r\n", b"\n"):
                continue                            # Windows 的 git 會改換行，不算有變
            (old / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, old / rel)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(new[rel])
        count += 1
        print(f"(course) 換了 {rel}")
    if not count:
        print("(course) 已經是最新的")
        return
    if old.exists():
        print(f"(course) 換掉的舊檔留在 {old}")
    print("(course) 你正在用的程式沒有動，要換成新版就打 course.py copy 加章號（自己改過的先另存）")


def cmd_hooks():
    """寫 ~/agent/.claude/settings.json：每個事件都叫 herd.py hook，要改檔時先問你。

    用這台電腦上 Python 與 herd.py 的完整路徑，並用 args 分開寫參數：
    這樣不經過終端機，Windows、Mac、Linux 都一樣，路徑有空白也沒關係。
    """
    hook = {"type": "command", "command": Path(sys.executable).as_posix(),
            "args": [(AGENT / "herd.py").as_posix(), "hook"]}
    hooks = {e: [{"hooks": [hook]}] for e in EVENTS}
    target = AGENT / ".claude" / "settings.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps({"hooks": hooks, "permissions": {"defaultMode": "default"}}, indent=2) + "\n", encoding="utf-8")
    print(f"(course) 鉤子設定寫在 {target}")
    plugin = AGENT / "chapters" / "ch03" / "opencode-herd.js"     # OpenCode 沒有鉤子，用外掛回報
    if plugin.exists():
        target = AGENT / ".opencode" / "plugins" / "herd" / "tui.js"
        target.parent.mkdir(parents=True, exist_ok=True)
        text = plugin.read_text(encoding="utf-8")
        target.write_text(text.replace('"python3"', json.dumps(Path(sys.executable).as_posix()), 1), encoding="utf-8")
        print(f"(course) OpenCode 的外掛寫在 {target}")


def found(name):
    return shutil.which(name) is not None


def try_key():
    """拿金鑰問一次有哪些模型，被拒或連不上就回一句話。不花額度。"""
    base_url = json.loads(SETTINGS.read_text(encoding="utf-8"))["base_url"]
    key = KEY.read_text(encoding="utf-8").split()[0]
    req = urllib.request.Request(base_url.rstrip("/") + "/models", headers={"Authorization": "Bearer " + key})
    try:
        urllib.request.urlopen(req, timeout=10).close()
    except urllib.error.HTTPError as e:
        if e.code == 403:
            return "模型那邊不給用（403）：用 Google 的，到 AI Studio 的 Projects 頁看專案要不要先驗證，不然就重打 python3 course.py setup"
        if e.code in (400, 401):
            return "金鑰被拒：剛建好的等一分鐘，還是不行就重打 python3 course.py setup"
        if e.code == 404:   # 429、5xx 是對方忙或額度用完，不算網址錯
            return "模型的網址回了 404：網址可能打錯，重打 python3 course.py setup 對一次網址"
    except (OSError, ValueError) as e:
        return "這台電腦的 Python 少了憑證：Mac 打開「應用程式」的 Python 資料夾，點兩下 Install Certificates.command，再檢查一次" if "CERTIFICATE_VERIFY" in str(e) else "連不到模型的網址：先看網路，再重打 python3 course.py setup 對一次網址"


def cmd_check():
    """一項一項看，缺的印出怎麼補。全部都有就印「都好了」。"""
    problems = []
    if sys.version_info < (3, 10):
        problems.append(f"Python 是 {sys.version.split()[0]}，要 3.10 以後")
    if not found("tmux"):
        how = "winget install marlocarlo.psmux" if os.name == "nt" else "照第 1 章裝 tmux"
        problems.append(f"找不到 tmux：{how}")
    spots = [Path.home() / ".local" / "bin", Path.home() / ".opencode" / "bin"]   # 後一個是 Mac、Linux 的 OpenCode
    if not (found("claude") or found("opencode")):
        have = [(n, d) for d in spots for n in ("claude", "opencode") if (d / n).exists() or (d / (n + ".exe")).exists()]
        if have:
            problems.append(f"{have[0][0]} 裝好了，但找不到指令：先開新的終端機再試，還是沒有就把 {have[0][1]} 加進 PATH（第 1 章安裝常見失敗那頁）")
        else:
            problems.append("找不到 claude 或 opencode：照第 1 章裝其中一個")
    if not KEY.exists() or not KEY.read_text(encoding="utf-8").split():
        problems.append("還沒有金鑰：打 python3 course.py setup")
    if not SETTINGS.exists():
        problems.append("還沒有網址與型號：打 python3 course.py setup")
    if KEY.exists() and KEY.read_text(encoding="utf-8").split() and SETTINGS.exists():
        problems += filter(None, [try_key()])
    for p in problems:
        print("(course) " + p)
    print("(course) 都好了" if not problems else f"(course) 還差 {len(problems)} 項")
    return 0 if not problems else 1


SKIP = {".git", "__pycache__", "chapters", "bot.env", "opencode.json", "bot.log", "keep.log", "keep.pid"}   # 範本有的、有祕密的、寫著這台電腦路徑的都不帶


def cmd_pack():
    out = AGENT / "agent.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(AGENT.rglob("*")):
            rel = f.relative_to(AGENT)
            if f.is_file() and not (set(rel.parts) & SKIP) and rel.as_posix() not in (".claude/settings.json", ".opencode/plugins/herd/tui.js") and f != out:
                z.write(f, rel.as_posix())
    print(f"(course) 打包好了：{out}（金鑰、bot.env 和這台電腦的設定不在裡面，解開後重打 setup 和 hooks）")


def cmd_unpack(path):
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():                 # 不准解到 ~/agent 外面
            if name.startswith("/") or ".." in Path(name).parts:
                sys.exit(f"(course) zip 裡有不安全的路徑：{name}")
        z.extractall(AGENT)
    print(f"(course) 解開到 {AGENT}")


LABEL = "caa-bot"                                 # 登記時用的名字，三個系統一樣

TASK = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers><LogonTrigger><UserId>{me}</UserId></LogonTrigger></Triggers>
  <Principals><Principal><UserId>{me}</UserId><LogonType>InteractiveToken</LogonType></Principal></Principals>
  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><ExecutionTimeLimit>PT0S</ExecutionTimeLimit></Settings>
  <Actions><Exec><Command>{python}</Command><Arguments>"{keep}"</Arguments><WorkingDirectory>{agent}</WorkingDirectory></Exec></Actions>
</Task>
"""

UNIT = """[Service]
WorkingDirectory={agent}
Environment="PATH={path}"
ExecStart="{python}" "{keep}"
Restart=always
RestartSec=30

[Install]
WantedBy=default.target
"""


def run(*command):
    r = subprocess.run(command, capture_output=True)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8" if os.name != "nt" else "mbcs", "replace").strip()


def cmd_autostart(what="status"):
    """登入電腦就自動跑 keep.py：Mac 用 launchd、Windows 用工作排程器、Linux 用 systemd。"""
    keep = AGENT / "keep.py"
    if what not in ("on", "off", "status"):
        sys.exit("(course) 要打 on、off 或 status")
    if what == "on" and not (keep.exists() and (AGENT / "bot.env").exists()):
        sys.exit("(course) 少了 keep.py 或 bot.env：照第 14 章先做好這兩個")
    if what == "off":
        (AGENT / "keep.pid").unlink(missing_ok=True)   # keep.py 看到檔不見了，30 秒內自己停
    if sys.platform == "darwin":
        file = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
        spot = f"gui/{os.getuid()}"
        if what != "status":
            run("launchctl", "bootout", f"{spot}/{LABEL}")
            file.unlink(missing_ok=True)
        if what == "on":                          # caffeinate -s：插著電就不睡
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(plistlib.dumps({
                "Label": LABEL, "ProgramArguments": ["/usr/bin/caffeinate", "-s", sys.executable, str(keep)],
                "WorkingDirectory": str(AGENT), "EnvironmentVariables": {"PATH": os.environ["PATH"]}, "RunAtLoad": True, "KeepAlive": True, "ThrottleInterval": 30,
                "StandardOutPath": str(AGENT / "keep.log"), "StandardErrorPath": str(AGENT / "keep.log")}))
            for _ in range(10):                   # 剛停掉的要等它收完，才登記得進去
                code, text = run("launchctl", "bootstrap", spot, str(file))
                if code == 0:
                    break
                time.sleep(1)
        else:
            code, text = run("launchctl", "print", f"{spot}/{LABEL}")
    elif os.name == "nt":
        file = CONF / (LABEL + ".xml")
        if what == "on":                          # pythonw：不跳出黑色視窗
            quiet = Path(sys.executable).with_name("pythonw.exe")
            me = run("whoami")[1]                 # 電腦名稱\帳號，公司或學校帳號也對
            values = {"me": me, "python": quiet if quiet.exists() else sys.executable, "keep": keep, "agent": AGENT}
            file.write_text(TASK.format(**{k: escape(str(v)) for k, v in values.items()}), encoding="utf-16")
            code, text = run("schtasks", "/create", "/f", "/tn", LABEL, "/xml", str(file))
            if code == 0:
                code, text = run("schtasks", "/run", "/tn", LABEL)
        elif what == "off":
            run("schtasks", "/delete", "/f", "/tn", LABEL)
        code, text = (code, text) if what == "on" else run("schtasks", "/query", "/tn", LABEL)
    else:
        file = Path.home() / ".config/systemd/user" / (LABEL + ".service")
        if what == "off":
            run("systemctl", "--user", "disable", "--now", LABEL)
            file.unlink(missing_ok=True)
        if what == "on":
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(UNIT.format(agent=AGENT, path=os.environ["PATH"], python=sys.executable, keep=keep), encoding="utf-8")
            run("systemctl", "--user", "daemon-reload")
            code, text = run("systemctl", "--user", "enable", "--now", LABEL)
        else:
            code, text = run("systemctl", "--user", "is-enabled", LABEL)
    if what == "on" and code != 0:
        sys.exit(f"(course) 登記失敗：{text}")
    print(f"(course) 登記好了，登入就會自動跑，設定寫在 {file}" if what == "on" else
          "(course) 現在有登記" if code == 0 else "(course) 現在沒有登記")


COMMANDS = {"setup": cmd_setup, "copy": cmd_copy, "update": cmd_update, "hooks": cmd_hooks, "check": cmd_check,
            "autostart": cmd_autostart, "pack": cmd_pack, "unpack": cmd_unpack}

if __name__ == "__main__":
    for out in (sys.stdout, sys.stderr): out.reconfigure(encoding="utf-8")   # Windows 預設不是 UTF-8
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(1)
    sys.exit(COMMANDS[sys.argv[1]](*sys.argv[2:]) or 0)
