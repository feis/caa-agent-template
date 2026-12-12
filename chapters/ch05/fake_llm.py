"""假的大型語言模型：照固定規則回應，不連網路。第 5 章示範用。

chat(messages, tools) 跟真的模型一樣：收一份歷史與可用的工具名字，回一則助理訊息，
要用工具就放在 tool_calls 裡。規則只夠演這一章的示範，不是真的模型：

- 有 delegate 可用（主代理）：先替每個 .log 檔派一個子代理，收齊回報後整理成一段話。
  系統提示裡有「條件寫進去」，交辦才會帶上使用者給的日期。
- 有 read_file 可用（子代理，或自己讀檔的主代理）：先讀任務裡的每個 .log 檔，
  再找 ERROR 那幾行。任務裡有日期就只留那一天的，沒有就只交回第一筆。
- 也有 append_report 可用：找到之後先寫進 report.md，再回報。
"""
import json
import re
import time

DELAY = 1.0  # 假裝每次回應要想 1 秒左右
ORDER = ["orders.log", "payments.log", "shipping.log"]  # 子代理依序晚 0.05 秒，寫檔不會同一瞬間


def call(i, name, arg, value):
    """做出一個工具呼叫。"""
    args = json.dumps({arg: value}, ensure_ascii=False)
    return {"id": f"call_{i}", "type": "function",
            "function": {"name": name, "arguments": args}}


def find_errors(name, text, day):
    """在一份日誌裡找 ERROR 那幾行。"""
    hits = [line for line in text.splitlines() if " ERROR " in line]
    if day:
        hits = [line for line in hits if line.startswith(day)]
    return [f"{name}：{line}" for line in hits[:1]]


def chat(messages, tools):
    system, task = messages[0]["content"], messages[1]["content"]
    results = [m["content"] for m in messages if m["role"] == "tool"]
    files = re.findall(r"[a-z]+\.log", task)
    wait = DELAY
    if len(files) == 1 and files[0] in ORDER:
        wait += 0.05 * ORDER.index(files[0])
    time.sleep(wait)
    found = re.search(r"\d{4}-\d\d-\d\d", task)
    day = found.group() if found else None

    if "delegate" in tools:
        if not results:
            calls = []
            for i, name in enumerate(files):
                text = f"{name}：找出 ERROR 那一行，交回那一行原文。"
                if day and "條件寫進去" in system:
                    text += f"只看 {day} 的。"
                calls.append(call(i, "delegate", "task", text))
            return {"role": "assistant", "content": None, "tool_calls": calls}
        answers = []
        for text in results:
            hits = re.findall(r"[a-z]+\.log：\d{4}-[^'\\\n]*", text)
            answers += hits[-1:] if hits else [text]
        return {"role": "assistant", "content": "\n".join(answers)}

    if not results:
        calls = [call(i, "read_file", "path", name) for i, name in enumerate(files)]
        return {"role": "assistant", "content": None, "tool_calls": calls}
    answers = []
    for name, text in zip(files, results):
        answers += find_errors(name, text, day)
    if "append_report" in tools and "寫好了" not in results:
        return {"role": "assistant", "content": None,
                "tool_calls": [call(9, "append_report", "line", answers[0])]}
    if "append_report" in tools:
        return {"role": "assistant", "content": "寫進 report.md 了"}
    return {"role": "assistant", "content": "\n".join(answers)}
