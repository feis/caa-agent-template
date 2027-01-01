#!/usr/bin/env python3
"""bot.py：常駐的個人助理（教學版），照原理班的 agent.py 做法寫成。

腦還是 agent.py 那個代理迴圈：agent(task, system, tools) 送訊息給模型，
模型要用工具就交給 run_tool 跑、把結果接回去，直到它不再要工具。
工具還是一個個普通的函式，說明書由 spec() 從函式的說明算出來。

跟原理班的 agent.py 比，改了這些：
  * 端點、型號、金鑰讀第 1 章 course.py setup 寫的 ~/.config/caa，有設環境變數就用環境變數的
  * 工作目錄改成助理自己的資料夾 BOT_HOME（沒設就是 bot-home），不是執行它的那個目錄
  * write_file 會順手開子資料夾
  * 多一張命令表 COMMANDS：python3 bot.py ask "要做的事"，之後每章多一個指令
  * 有設 BOT_MCP 就接上一個 MCP 伺服器，它的工具也放進 TOOLS
  * agent() 不再把整段對話印出來（拿掉 show_with_tools），每用一次工具在 stderr 印一行，
    stdout 只留最後的回答，排程與別的助理才接得起來
  * 先拿掉 run_command 與 sandboxed，第 10 章把指令關進助理的資料夾再加回來
  * 不做壓縮（原理班第 14 章講過）：助理每件事都是一場新的對話，
    要一直記得的事放記憶與工作日誌（第 10 章）

用法（金鑰放在 ~/.config/caa/key；只用標準函式庫，不必 pip install）：
    python3 course.py setup        # 第 1 章做過就不用再做
    python3 bot.py ask "寫一個 hello.txt，內容是你好"
"""

import json, os, pathlib, subprocess, sys, urllib.request
import time, urllib.error

CONF = pathlib.Path.home() / ".config/caa"   # 第 1 章 course.py setup 寫在這裡
SAVED = json.loads((CONF / "settings.json").read_text(encoding="utf-8")) if (CONF / "settings.json").exists() else {}
BASE_URL, MODEL = os.environ.get("LLM_BASE_URL") or SAVED["base_url"], os.environ.get("LLM_MODEL") or SAVED["model"]
API_KEY = os.environ.get("LLM_API_KEY", "").strip() or (CONF / "key").read_text().split()[0]
WORKSPACE = pathlib.Path(os.environ.get("BOT_HOME", "bot-home")).resolve()   # 助理自己的資料夾

READ_LINES = 50        # read_file 一次最多回幾行
READ = set()           # 這一次讀過哪些檔案


# ── 工具：跟 agent.py 一樣，一個工具就是一個函式 ─────────────────

def safe_path(path):
    resolved = (WORKSPACE / path).resolve()
    if WORKSPACE not in resolved.parents and resolved != WORKSPACE:
        raise ValueError(f"路徑 {path} 不在助理的資料夾裡，拒絕存取")
    return resolved

def list_files(directory="."):
    """列出助理資料夾裡某個目錄的檔案。

    directory: 要列出的目錄，整個資料夾就給 .
    """
    return "\n".join(sorted(os.listdir(safe_path(directory)))) or "（空的）"

def read_file(path, start=1):
    """讀出一個檔案的內容，一次最多 50 行。

    path: 要讀的檔名
    start: 從第幾行開始讀，第一次讀給 1
    """
    target = safe_path(path)
    lines = target.read_text(encoding="utf-8").split("\n")
    first = int(start)                        # 大型語言模型給的是一段文字
    part = lines[first - 1:first - 1 + READ_LINES]
    READ.add(target)                          # 記下讀過，write_file 才肯蓋掉它
    text = "\n".join(part)
    if len(lines) > READ_LINES:
        last = first + len(part) - 1
        text = text + f"\n(共 {len(lines)} 行，這是第 {first} 到 {last} 行)"
    return text

def write_file(path, content):
    """把內容寫進一個檔案。

    path: 要寫的檔名
    content: 要寫進去的完整內容
    """
    target = safe_path(path)
    if os.path.exists(target) and target not in READ:
        return f"拒絕：{path} 已經存在，先用 read_file 讀過再改"
    os.makedirs(target.parent, exist_ok=True)   # 子資料夾沒有就開
    target.write_text(content, encoding="utf-8")
    READ.add(target)                          # 自己寫的，內容就知道了
    return f"已寫入 {path}"

TOOLS = {"list_files": list_files, "read_file": read_file,   # 名字對函式，給程式查
         "write_file": write_file}


def mcp_connect(command):
    """接上一個 MCP 伺服器：問它有哪些工具，每一個都放進 TOOLS，呼叫時交給伺服器跑。"""
    server = subprocess.Popen(command, shell=True, encoding="utf-8",      # 伺服器是另一個行程
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def send(msg):                    # 一則訊息寫成一行，送進伺服器的標準輸入
        server.stdin.write(json.dumps(msg) + "\n")
        server.stdin.flush()

    def request(msg_id, method, params):   # 送一則請求，讀回它回的那一行
        send({"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params})
        line = server.stdout.readline()
        if not line:                  # 伺服器結束了：一開就結束多半是指令打錯
            raise RuntimeError(f"外部工具伺服器沒有回應：{command}")
        return json.loads(line)["result"]

    request(1, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                              "clientInfo": {"name": "bot", "version": "1"}})
    send({"jsonrpc": "2.0", "method": "notifications/initialized"})   # 通知：不等回應
    for t in request(2, "tools/list", {})["tools"]:
        def call(_name=t["name"], **args):     # 預設值把這一輪的工具名字留住
            result = request(os.urandom(4).hex(), "tools/call", {"name": _name, "arguments": args})
            return "\n".join(c.get("text", "") for c in result["content"])
        call.schema = {"type": "function",     # 說明書伺服器給了，換成端點認得的欄位名
                       "function": {"name": t["name"], "description": t.get("description", ""),
                                    "parameters": t["inputSchema"]}}
        TOOLS[t["name"]] = call


# ── 代理迴圈：跟 agent.py 一樣 ───────────────────────────────

def spec(fn):                         # 從函式自己的說明，產出送出去的說明書
    if hasattr(fn, "schema"):         # MCP 伺服器的工具，說明書是伺服器給的
        return fn.schema
    doc = fn.__doc__.strip().split("\n")
    props, required = {}, []
    for line in doc[1:]:              # 第一行講工具做什麼，之後一行一個參數
        name, sep, desc = line.partition(":")
        if sep == "":
            continue
        props[name.strip()] = {"type": "string", "description": desc.strip()}
        required.append(name.strip())
    shape = {"type": "object", "properties": props, "required": required}
    return {"type": "function",
            "function": {"name": fn.__name__, "description": doc[0],
                         "parameters": shape}}

def chat(messages, schema):
    body = json.dumps({"model": MODEL, "messages": messages, "tools": schema}).encode()
    head = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0",
            "Authorization": "Bearer " + API_KEY}
    req = urllib.request.Request(BASE_URL + "/chat/completions", data=body, headers=head)
    data = send_with_retry(req)
    return data["choices"][0]["message"]

def send_with_retry(req):             # 原理班附錄〈接上雲端〉的重試：429 與 5xx 等一下再送
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code in [401, 403] or e.code == 400 and b"API key" in e.read():   # 金鑰錯：重試也沒用，Google 回 400
                raise RuntimeError(f"金鑰被拒（{e.code}）：" + ("用 Google 的，到 AI Studio 看專案要不要驗證，金鑰被封就換一把" if e.code == 403 else "貼錯了，或課堂金鑰已過期，換成自己的"))
            if e.code not in [429, 500, 502, 503, 504]:
                raise
            if attempt == 4:
                raise RuntimeError("重試 5 次仍失敗，晚點再跑或換一個型號")
            wait = int(e.headers.get("Retry-After") or 2 ** attempt)
            print(f"(bot) {e.code}，等 {wait} 秒再試", file=sys.stderr)
            time.sleep(wait)

def system_prompt():
    text = "你是使用者的個人助理。用臺灣慣用的繁體中文回答，簡短。需要時用工具。"
    return text

def run_tool(tool_call, tools):
    name = tool_call["function"]["name"]
    if name not in tools:
        return f"錯誤：沒有 {name} 這個工具"
    try:
        args = json.loads(tool_call["function"]["arguments"] or "{}")   # 參數壞掉也算錯誤，交回去讓它重來
        return tools[name](**args)
    except Exception as exc:
        return f"錯誤：{exc}"

def agent(task, system, tools):               # 一支代理靠外面給的這三樣東西
    schema = [spec(fn) for fn in tools.values()]   # 說明書從工具算出來，隨請求送出去
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": task}]
    for step in range(12):                    # 步數上限，跑不完就停
        msg = chat(messages, schema)
        messages.append(msg)
        calls = msg.get("tool_calls") or []
        if len(calls) == 0:                   # 沒有要求工具，任務就做完了
            return messages
        for tool_call in calls:
            result = run_tool(tool_call, tools)
            print(f"(工具) {tool_call['function']['name']} → {result[:60]}", file=sys.stderr)
            messages.append({"role": "tool", "content": result,
                             "tool_call_id": tool_call["id"]})
    messages.append({"role": "assistant", "content": "（走了 12 步還沒做完，先停下來）"})
    return messages

def reply(task):                      # 交出一件事，只拿回最後那一句
    return agent(task, system_prompt(), TOOLS)[-1]["content"] or ""


def cmd_ask(*words):
    """做一件事，印出回答。"""
    print(reply(" ".join(words)))

COMMANDS = {
    "ask": cmd_ask,
}
os.environ["PYTHONUTF8"] = "1"; [out.reconfigure(encoding="utf-8") for out in (sys.stdout, sys.stderr)]   # Windows 預設不是 UTF-8
if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("用法：python3 bot.py " + "|".join(COMMANDS) + " ...")
        sys.exit(1)
    os.makedirs(WORKSPACE, exist_ok=True)
    if os.environ.get("BOT_MCP"):             # 有設就接上外部工具伺服器
        mcp_connect(os.environ["BOT_MCP"])
    COMMANDS[sys.argv[1]](*sys.argv[2:])
