"""第 5 章示範：主代理把讀日誌的工作派給子代理（教學版）。

模型是同一個資料夾裡 fake_llm.py 的假模型，照固定規則回應，不連網路。
先跑 python3 make_logs.py 做出 demo/ 與三份日誌，再選一種跑法：

    python3 subagent_demo.py alone      主代理自己讀三份
    python3 subagent_demo.py one        一次派一個子代理
    python3 subagent_demo.py parallel   三個子代理一起跑
    python3 subagent_demo.py full       錯誤示範：子代理把整份歷史交回來
    python3 subagent_demo.py vague      錯誤示範：交辦沒寫條件
    python3 subagent_demo.py clash      錯誤示範：子代理一起改同一個檔

最後加 --show，印出主代理的整份歷史，例如 python3 subagent_demo.py one --show
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from fake_llm import chat
sys.stdout.reconfigure(encoding="utf-8")   # Windows 預設不是 UTF-8
MODE = "one"
if len(sys.argv) > 1:
    MODE = sys.argv[1]               # alone、one、parallel、full、vague、clash
LIMIT = 3          # 同時最多幾個子代理
START = time.time()
SENT = []          # 每次送給模型的詞元粗估，最後加總

TASK = "orders.log、payments.log、shipping.log 各有錯誤，只看 2026-12-10 的，各找出一行。"
MAIN = "你是主代理。讀檔的工作一律交給 delegate，一個檔案派一個子代理，自己不讀檔。"
RULE = "交辦時把使用者給的條件寫進去，子代理看不到這段對話。"
SUB = "你是子代理，只能靠工具認識檔案。做完用一句話回報。"


def say(text):
    print(f"(程式) {time.time() - START:4.1f} 秒 {text}")


def estimate_tokens(messages):
    return len(str(messages)) // 4      # 粗估：約 4 個字元 1 個詞元


def read_file(path):
    """讀一個檔案的全部內容。"""
    with open(os.path.join("demo", path), encoding="utf-8") as f:
        return f.read()


def append_report(line):
    """在 report.md 最後加一行。"""
    old = read_file("report.md")
    time.sleep(0.5)                     # 讀完到寫回之間，還在做別的事
    with open(os.path.join("demo", "report.md"), "w", encoding="utf-8") as f:
        f.write(old + line + "\n")
    return "寫好了"


def delegate(task):
    """把要讀很多內容的工作交給一個新的代理，只拿回它最後那一句。"""
    who = "子代理 " + task.split("：")[0]
    say(f"{who} 開工")
    tools = ["read_file"]
    if MODE == "clash":
        tools.append("append_report")
    sub = agent(task, SUB, tools, who)  # 一份全新的歷史
    if MODE == "full":
        return str(sub)                 # 錯誤示範：整份歷史交回去
    return sub[-1]["content"]           # 只交回最後一則


TOOLS = {"read_file": read_file, "append_report": append_report, "delegate": delegate}


def arg_of(call):
    """工具呼叫的參數（這一章的工具都只有一個參數）。"""
    return list(json.loads(call["function"]["arguments"]).values())[0]


def run_one(call):
    """跑一個工具呼叫，做成一則工具訊息。"""
    name = call["function"]["name"]
    return {"role": "tool", "content": TOOLS[name](arg_of(call)), "tool_call_id": call["id"]}


def run_tools(calls):
    if MODE in ("parallel", "clash"):   # 一起跑，最多 LIMIT 個
        with ThreadPoolExecutor(max_workers=LIMIT) as pool:
            return list(pool.map(run_one, calls))
    return [run_one(call) for call in calls]   # 一個做完才換下一個


def agent(task, system, tools, who):
    """代理迴圈：問模型、照它要的跑工具，直到它不再要工具。"""
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": task}]
    for step in range(12):
        SENT.append(estimate_tokens(messages))
        msg = chat(messages, tools)
        messages.append(msg)
        calls = msg.get("tool_calls", [])
        if len(calls) == 0:
            break
        for reply in run_tools(calls):
            messages.append(reply)
    say(f"{who} 做完，歷史粗估 {estimate_tokens(messages)} 詞元")
    return messages


def show(messages):
    """每則印一行，太長的只印開頭，後面註明共幾個字。"""
    label = {"system": "系統", "user": "用戶", "assistant": "助理", "tool": "工具"}
    for m in messages:
        text = (m["content"] or "").replace("\n", " ")
        if len(text) > 30:
            text = text[:30] + f"…（共 {len(text)} 字）"
        print(f"[{label[m['role']]}] {text}")
        for call in m.get("tool_calls", []):
            print(f"<呼叫> {call['function']['name']}({arg_of(call)[:60]})")


if MODE == "alone":
    main = agent(TASK, "你是主代理，自己讀檔。", ["read_file"], "主代理")
else:
    if MODE == "clash":
        open(os.path.join("demo", "report.md"), "w").close()
    system = MAIN + RULE
    if MODE == "vague":
        system = MAIN
    main = agent(TASK, system, ["delegate"], "主代理")
if "--show" in sys.argv:
    show(main)
print(main[-1]["content"])
say(f"全部送給模型的詞元粗估 {sum(SENT)}")
