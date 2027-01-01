"""herd.py：管好幾個程式代理人的小工具（教學版）。

分頁交給 tmux，這支程式只負責開分頁、看狀態、等待、派工、還原。
用法：python3 herd.py <指令> [參數]，指令見最底下的 COMMANDS。
"""
import json
import os
import re
import subprocess
import sys
import time

SESSION = "herd"                      # 所有分頁都開在這個 tmux 工作階段裡
HOME = os.path.abspath(os.environ.get("HERD_HOME", os.path.expanduser("~/.herd")))
EVENTS = os.path.join(HOME, "events.jsonl")
SESSIONS = os.path.join(HOME, "sessions")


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
        sys.exit(f"(herd) 已經有叫 {name} 的分頁了，換個名字，或先 kill {name}")
    command = list(command) or (["bash", "+O", "checkwinsize"] if os.name == "nt" else [os.environ.get("SHELL", "bash")])
    if has_session():
        how = ["new-window", "-d", "-t", SESSION]
    else:
        how = ["new-session", "-d", "-s", SESSION]
    pane = tmux(*how, "-P", "-F", "#{pane_id}", "-n", name, "-c", os.getcwd(), *command)
    # 程式結束後分頁留著，才看得到它為什麼結束
    tmux("set-option", "-w", "-t", f"{SESSION}:{name}", "remain-on-exit", "on")
    if name not in panes():
        sys.exit(f"(herd) {name} 一開就結束了：開一個 shell 分頁，在裡面打同一道指令看錯誤")
    # tmux 重開後分頁編號會從頭數，先記一筆「新分頁」，之前同編號的回報就不算了
    log({"pane": pane.strip(), "state": "unknown"})
    print(f"(herd) 開好分頁 {name}，要看它就打 tmux attach -t {SESSION}")


def screen(name, lines=30):
    """分頁畫面的最後幾行（去掉底下的空白行）。"""
    text = tmux("capture-pane", "-p", "-t", target(name), "-S", f"-{lines}")
    return "\n".join(text.rstrip().splitlines()[-lines:])


def cmd_read(name, lines="30"):
    """印出分頁畫面的最後幾行。"""
    print(screen(name, int(lines)).rstrip())
    log({"pane": panes().get(name), "state": "seen"})


def cmd_send(name, text):
    """打字給分頁：先送文字，隔一下再按 Enter，免得 Enter 被當成貼上的一部分。"""
    to = target(name)
    tmux("send-keys", "-t", to, "-l", "--", text)  # -- 之後一律當文字，「- 」開頭也送得出去
    time.sleep(0.5)
    tmux("send-keys", "-t", to, "Enter")


def cmd_kill(name):
    """關掉一個分頁（第 2 章的練習）。"""
    target(name); tmux("kill-window", "-t", f"{SESSION}:{name}")   # Windows 的 tmux 用編號會關錯，用名字
    gone = os.path.join(SESSIONS, f"{name}.json")   # 自己關掉的，restore 不再接回
    if os.path.exists(gone): os.remove(gone)


# ── 第 3 章：狀態 ─────────────────────────────────────────────
# 程式代理人的鉤子每發生一件事，就呼叫 `herd.py hook`，寫一行到 events.jsonl。

def log(event):
    """事件日誌加一行。seq 是毫秒時間，越晚越大，用來丟掉晚到的舊回報。"""
    os.makedirs(HOME, exist_ok=True)
    event["seq"] = time.time_ns() // 1_000_000
    with open(EVENTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def read_events():
    if not os.path.exists(EVENTS):
        return []
    with open(EVENTS, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# Claude Code 的鉤子事件 → 狀態
HOOK_STATE = {
    "SessionStart": "idle",
    "UserPromptSubmit": "working",
    "PreToolUse": "working",
    "PostToolUse": "working",
    "Stop": "done",
}


def cmd_hook():
    """給 Claude Code 鉤子呼叫：從標準輸入讀事件，換成狀態寫進日誌。出錯就安靜結束，不能擋到程式代理人。"""
    try:
        data = json.load(sys.stdin.buffer)
        pane = os.environ.get("TMUX_PANE")
        name = data.get("hook_event_name")
        state = HOOK_STATE.get(name)
        if name == "Notification" and data.get("notification_type") == "permission_prompt":
            state = "blocked"
        if state:
            log({"pane": pane, "session": data.get("session_id"), "state": state, "event": name})
        register(name, data, pane)
    except Exception:
        pass


def cmd_report(state):
    """給沒有鉤子的程式代理人（例如 OpenCode 外掛）呼叫：herd.py report working。"""
    log({"pane": os.environ.get("TMUX_PANE"), "state": state})


def hook_state(pane_id):
    """這個分頁最後回報的狀態。做完後被 read 看過就變成 idle。"""
    state, session, seq = "unknown", None, 0
    for e in read_events():
        if e.get("pane") != pane_id or e["seq"] < seq:
            continue  # 別的分頁，或晚到的舊回報
        seq = e["seq"]
        if e["state"] == "seen":
            state = "idle" if state == "done" else state
        elif e["state"] == "unknown":
            state, session = "unknown", None  # 同一個編號開了新分頁
        else:
            state, session = e["state"], e.get("session") or session
    return state, session


# 鉤子沒涵蓋的情況，看畫面補位：（規則名稱, 畫面上要出現的字, 判成的狀態）
SCREEN_RULES = [
    ("權限確認框", r"Do you want to (proceed|make this edit)", "blocked"),
    ("選單等你選", r"❯ 1\. ", "blocked"),
    ("信任資料夾", r"trust (the files in )?this folder", "blocked"),
    ("登入失效", r"^[ │]*(Login expired|Please run /login)", "blocked"),  # 行首才算，程式碼裡的字不算
]


def screen_rule(name):
    # 只看現在畫面的最後 10 行：捲上去的舊字不算，答完問題就不會一直卡著
    lines = tmux("capture-pane", "-p", "-t", target(name)).rstrip().splitlines()
    text = "\n".join(lines[-10:])
    for rule, pattern, state in SCREEN_RULES:
        if re.search(pattern, text, re.M):
            return rule, state
    return None, None


def state_of(name, pane_id):
    if tmux("display-message", "-p", "-t", pane_id, "#{pane_dead}").strip() == "1":
        return "exited"  # 程式已經結束，分頁只是留著給人看
    state, _ = hook_state(pane_id)
    rule, ruled = screen_rule(name)
    if ruled and state in ("unknown", "working", "idle"):
        return ruled
    return state


def cmd_list():
    """每個分頁一行：名字、狀態。"""
    for name, pane_id in panes().items():
        print(f"{name:12} {state_of(name, pane_id)}")


def cmd_explain(name):
    """印出為什麼判成這個狀態。"""
    pane_id = target(name)
    state, session = hook_state(pane_id)
    rule, ruled = screen_rule(name)
    print(f"鉤子最後回報：{state}（對話 {session}）")
    print(f"畫面規則：{rule or '沒有命中'}")
    print(f"判定：{state_of(name, pane_id)}")


# ── 第 4 章：等待與通知 ───────────────────────────────────────

def cmd_wait(name, until="done,blocked", timeout="600", since=None):
    """等分頁做完或卡住。只認現在這個對話，也只認開始等之後才做完的那一輪。"""
    targets = until.split(",")
    since = int(since or time.time_ns() // 1_000_000)  # 之前做完、還沒人看的那一輪不算
    pane_id = target(name)
    state, session = hook_state(pane_id)
    end = time.time() + float(timeout)
    while time.time() < end:
        now = state_of(name, pane_id)
        cur_session = hook_state(pane_id)[1]
        if session is None:
            session = cur_session  # 第一次有對話回報時鎖定它
        if cur_session == session:
            # 開始等之後有沒有一筆「做完」（中途有人 read 過、變成 idle 也算）
            if "done" in targets and any(e.get("pane") == pane_id and e["state"] == "done"
                                         and e["seq"] >= since for e in read_events()):
                print(f"(herd) {name} done")
                return
            if now in targets and now != "done":
                print(f"(herd) {name} {now}")
                return
        time.sleep(1)
    print(f"(herd) 等了 {timeout} 秒，{name} 還是 {state_of(name, pane_id)}")
    sys.exit(1)


def notify(text):
    """通知：響一聲、印一行。Mac、Windows、Linux 都一樣。"""
    # \a 是響鈴字元，終端機收到會叫一聲，畫面上不會多一個字
    # flush=True 是馬上印出來，不要留在緩衝區裡
    now = time.strftime("%H:%M")
    print(f"\a{now} {text}", flush=True)


def cmd_watch(blocked_after="60"):
    """常駐看守：卡住超過一段時間、或做完了，各通知一次，狀態變了才重新算。"""
    start_board()
    since, told = {}, {}
    while True:
        for name, pane_id in panes().items():
            state = state_of(name, pane_id)
            STATES[name] = state
            if state != since.get(name, (None,))[0]:
                since[name] = (state, time.time())
                told.pop(name, None)
            waited = time.time() - since[name][1]
            if name in told:
                continue
            if state == "blocked" and waited > float(blocked_after):
                notify(f"{name} 卡住 {int(waited)} 秒了")
                told[name] = True
            elif state == "done":
                notify(f"{name} 做完了")
                told[name] = True
        time.sleep(2)


# ── 第 6 章：程式代理人互相派工 ───────────────────────────────────

def cmd_prompt(name, text, *flags):
    """交辦給另一個程式代理人。對方卡住就不送。送了 5 秒內沒開始工作，判成「可能沒送到」。"""
    pane_id = target(name)
    if state_of(name, pane_id) == "blocked":
        print(f"(herd) {name} 正在等人回答，先不送。用 herd.py read {name} 看畫面")
        sys.exit(2)
    sent_at = time.time_ns() // 1_000_000
    cmd_send(name, text)
    for _ in range(10):
        time.sleep(0.5)
        # 只認送出之後「收到使用者訊息」那一筆，對方自己在跑工具的回報不算
        if any(e.get("pane") == pane_id and e["seq"] > sent_at
               and e.get("event", e["state"]) in ("UserPromptSubmit", "working")
               for e in read_events()):
            break
    else:
        print(f"(herd) 送出後 5 秒 {name} 還沒開始工作，先讀畫面再決定要不要重送，免得重複交辦")
        sys.exit(3)
    if "--wait" in flags:
        cmd_wait(name, since=sent_at)
        print(screen(name, 20).rstrip())


# ── 第 7 章：網頁狀態板 ───────────────────────────────────────
# 只放狀態，不放畫面：畫面上常有金鑰和私人內容。

STATES = {}
COLORS = {"working": "#2b8a3e", "blocked": "#e03131", "done": "#1971c2",
          "idle": "#868e96", "unknown": "#adb5bd"}


def start_board(port=5250):
    import http.server, socket
    import html, secrets
    import threading
    lan = "--lan" in sys.argv
    token = secrets.token_urlsafe(8) if lan else None

    class Board(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if token and f"t={token}" not in self.path:
                self.send_error(403)
                return
            if self.path.startswith("/api"):
                body = json.dumps(STATES, ensure_ascii=False)
                kind = "application/json"
            else:
                order = sorted(STATES, key=lambda n: STATES[n] != "done")  # 做完的排上面
                rows = "".join(
                    f'<p><span style="color:{COLORS.get(STATES[n], "#adb5bd")}">●</span> {html.escape(n)}　{STATES[n]}</p>'
                    for n in order)
                body = f'<meta http-equiv="refresh" content="3"><meta name="viewport" content="width=device-width">{rows}'
                kind = "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass
    if socket.socket().connect_ex(("127.0.0.1", port)) == 0: sys.exit(f"(herd) {port} 埠已經有人在用，可能已經有一個 watch 在跑")
    host = "0.0.0.0" if lan else "127.0.0.1"
    try:
        server = http.server.ThreadingHTTPServer((host, port), Board)
    except OSError:
        sys.exit(f"(herd) {port} 埠已經有人在用，可能已經有一個 watch 在跑")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"(herd) 狀態板 http://{host}:{port}/" + (f"?t={token}" if token else ""))


# ── 第 8 章：重開還原 ─────────────────────────────────────────
# 程式代理人開工時登記「怎麼接回這段對話」，使用者正常結束就撤銷登記。

def register(event, data, pane):
    if not pane:
        return
    name = tmux("display-message", "-p", "-t", pane, "#{window_name}").strip()
    path = os.path.join(SESSIONS, f"{name}.json")
    if event == "SessionStart":
        os.makedirs(SESSIONS, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"name": name, "cwd": data.get("cwd"),
                       "resume": ["claude", "--resume", data.get("session_id")]}, f)
    elif event == "SessionEnd" and os.path.exists(path):
        os.remove(path)  # 正常結束。沒撤銷就消失的，是當機或重開機


def cmd_restore():
    """把登記過、但現在不在的分頁接回原本的對話。接不回來的分頁會留著顯示錯誤。"""
    alive = panes()
    for file in sorted(os.listdir(SESSIONS)) if os.path.isdir(SESSIONS) else []:
        with open(os.path.join(SESSIONS, file), encoding="utf-8") as f:
            s = json.load(f)
        if s["name"] in alive:
            if state_of(s["name"], alive[s["name"]]) != "exited":
                continue
            tmux("kill-window", "-t", f"{SESSION}:{s['name']}")  # 掛掉留著的視窗先收掉
        os.chdir(s["cwd"])
        cmd_new(s["name"], *s["resume"])
        print(f"(herd) 接回 {s['name']}：{' '.join(s['resume'])}")


COMMANDS = {
    "new": cmd_new,
    "read": cmd_read,
    "send": cmd_send,
    "kill": cmd_kill,
    "hook": cmd_hook,
    "report": cmd_report,
    "list": cmd_list,
    "explain": cmd_explain,
    "wait": cmd_wait,
    "watch": cmd_watch,
    "prompt": cmd_prompt,
    "restore": cmd_restore,
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("用法：python3 herd.py " + "|".join(COMMANDS) + " ...")
        sys.exit(1)
    for out in (sys.stdout, sys.stderr): out.reconfigure(encoding="utf-8")   # Windows 預設不是 UTF-8
    args = sys.argv[2:]
    args = [re.sub(r"^[A-Z]:/(.*/)?Program(s| Files)/Git/", "/", a) for a in args if a != "--lan"]   # Git Bash 會改寫 /exit，改回來
    COMMANDS[sys.argv[1]](*args)
