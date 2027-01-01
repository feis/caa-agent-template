"""keep.py：讓助理一直開著（第 14 章）。停了就重開，改了程式或設定也重開。

用法：python3 keep.py，三個系統一樣。開機就跑交給 python3 course.py autostart on。
"""
import contextlib, os, pathlib, shutil, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent          # ~/agent
CONF = pathlib.Path.home() / ".config/caa"
WATCH = [HERE / "bot.py", HERE / "bot.env", CONF / "settings.json", CONF / "key"]

def settings():
    """現在的環境變數，加上 bot.env 裡有填的每一行。"""
    env = dict(os.environ, BOT_HOME=str(HERE / "bot-home"), PYTHONUNBUFFERED="1")
    for line in (HERE / "bot.env").read_text(encoding="utf-8-sig").splitlines():
        name, eq, value = line.partition("=")
        if value.strip() and not line.startswith("#"):
            env[name.strip()] = value.strip()
    if os.name == "nt" and shutil.which("git"):         # 登入自動跑時沒有 Git Bash，ls、cat 要自己補上
        env["PATH"] += ";" + str(pathlib.Path(shutil.which("git")).parents[1] / "usr" / "bin")
    return env

def changed():
    return [f.stat().st_mtime for f in WATCH if f.exists()]

LOCK = threading.Lock()

def log(text):
    """在 bot.log 最後加一行，前面寫時間。每次開了就關，兩支同時印也不會互相蓋掉。"""
    now = time.strftime("%m-%d %H:%M ")
    with LOCK, contextlib.suppress(OSError), open(HERE / "bot.log", "a", encoding="utf-8") as f:   # 磁碟滿了就跳過
        f.write(now + text.removeprefix(now).rstrip() + "\n")   # loop 那行自己有時間，不寫兩次

def start(name):
    """開 bot.py 的一支，它印的每一行都交給 log。"""
    log(f"(keep) 開 {name}")
    job = subprocess.Popen([sys.executable, "bot.py", name], cwd=HERE, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    job.reader = threading.Thread(target=lambda: [log(line) for line in job.stdout], daemon=True)
    job.reader.start()
    return job

def stop(job):
    """關掉一支。它叫起來的 tick 還在做的話，等它做完，不然同一批收件匣會做兩次。"""
    job.kill()
    job.reader.join(600)

ME, PID = str(os.getpid()), HERE / "keep.pid"
PID.write_text(ME)                                      # 後開的那一支會蓋掉它，同時只留一支
running, seen = {}, None
while True:
    mine = PID.exists() and PID.read_text() == ME       # off 會刪掉這個檔
    if not mine or changed() != seen:                   # 要停了、第一次，或改過程式、設定
        for job in running.values():
            stop(job)
        if not mine:
            sys.exit("(keep) 停了")
        running, seen, env = {}, changed(), settings()
    for name in ["loop", "telegram"] if env.get("TELEGRAM_TOKEN") else ["loop"]:
        if name not in running or running[name].poll() is not None:   # 還沒開，或停了
            running[name] = start(name)
    time.sleep(30)
