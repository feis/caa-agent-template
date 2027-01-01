#!/usr/bin/env python3
"""evals.py：替 bot.py 打分數的小評測（第 15 章）。

題目寫在 evals.json，一題一個 {}：
  name      題目的名字
  task      要交給助理的事，照你平常會講的話寫
  files     （可不寫）開跑前先放進助理資料夾的檔案，{"檔名": "內容"}
  file、contains  （可不寫）跑完去看助理資料夾裡那個檔有沒有這段字：看它做了什麼，不看它說了什麼
                  file 可以寫 memory/*.md 這種「任何一個符合的檔」
  rubric    （可不寫）評分標準，交給評審模型讀助理的回答、用過的工具、留下的檔案，判過或不過
file 與 rubric 兩樣都寫，就兩關都要過。

每一題跑 k 次（預設 3），每一次都在一個全新的空資料夾裡跑：
彼此不影響，也不會動到你自己的 bot-home。要核可的動作一律當成你按了拒絕。

用法（跟 bot.py 用同一組網址、型號、金鑰）：
    python3 evals.py        # 每題跑 3 次
    python3 evals.py 1      # 每題只跑 1 次，先試題目寫得對不對
畫面上印每一次過不過與理由，最後印兩個數字；每一次的回答、工具紀錄、理由都存進 eval-runs/。
想換一個模型當評審：export JUDGE_MODEL="型號"，沒設就跟助理用同一個。
"""

import json, os, pathlib, shutil, subprocess, sys, tempfile, time, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
from bot import API_KEY, BASE_URL, MODEL, send_with_retry   # 網址、型號、金鑰跟同一個資料夾的 bot.py 用同一份
JUDGE_MODEL = os.environ.get("JUDGE_MODEL") or MODEL
os.environ["PYTHONUTF8"] = "1"        # Windows 預設不是 UTF-8：叫起來的 bot.py 也照 UTF-8 印
for out in (sys.stdout, sys.stderr): out.reconfigure(encoding="utf-8")
RUNS = HERE / "eval-runs"             # 結果與花費都記在這裡

JUDGE = """你是評審，替一個個人助理這一次的表現打分。
只照評分標準判，標準沒寫的不要自己加。回答寫得長不代表比較好。
助理說它做了什麼不算數，要看工具紀錄與留下的檔案。
第一行只寫「過」或「不過」，第二行用一句話說理由。"""


def run_bot(case, home):
    """在 home 這個全新的資料夾裡，叫 bot.py 做一次這件事。"""
    for name, content in case.get("files", {}).items():   # 題目要先放好的檔
        (home / name).parent.mkdir(parents=True, exist_ok=True)
        (home / name).write_text(content, encoding="utf-8")
    env = dict(os.environ, BOT_HOME=str(home), BOT_NAME="eval-" + MODEL,   # 花費照型號分開記
               BOT_LEDGER=str(RUNS), TELEGRAM_TOKEN="", BOT_MCP="")    # 不發卡片、不接外部工具，花費記在 eval-runs/ledger.jsonl
    return subprocess.run([sys.executable, str(HERE / "bot.py"), "ask", case["task"]], env=env,
                          stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=300)

def leftovers(home):
    """助理留下的檔案，每個只取前 1000 字（工作日誌跟回答重複，不放）。"""
    out = []
    for f in sorted(home.rglob("*")):
        if f.is_file() and "journal" not in f.parts:
            text = f.read_text(encoding="utf-8", errors="replace")
            more = "\n（後面還有，省略）" if len(text) > 1000 else ""
            out.append(f"--- {f.relative_to(home)}\n" + text[:1000] + more)
    return "\n".join(out) or "（沒有檔案）"

def judge(case, answer, tools, files):
    """請評審模型照 rubric 判一次，回傳（過不過, 評審說的話）。"""
    text = (f"交給助理的事：{case['task']}\n\n評分標準：{case['rubric']}\n\n"
            f"助理用過的工具：\n{tools or '（沒有用工具）'}\n\n助理資料夾裡的檔案：\n{files}\n\n"
            f"助理最後的回答：\n{answer}")
    body = json.dumps({"model": JUDGE_MODEL, "temperature": 0,
                       "messages": [{"role": "system", "content": JUDGE},
                                    {"role": "user", "content": text}]}).encode()
    head = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0",
            "Authorization": "Bearer " + API_KEY}
    req = urllib.request.Request(BASE_URL + "/chat/completions", data=body, headers=head)
    said = (send_with_retry(req)["choices"][0]["message"]["content"] or "").strip()   # 跟助理同一套重試與金鑰訊息
    return said.lstrip("*# ").startswith("過"), said.partition("\n")[2].strip() or said

def trial(case):
    """跑一次、判一次，回傳一筆紀錄。"""
    home = pathlib.Path(tempfile.mkdtemp(prefix="eval-"))
    try:
        r = run_bot(case, home)
    except subprocess.TimeoutExpired as e:   # 做到一半的工具紀錄留下來，看它卡在哪
        shutil.rmtree(home)
        tools = e.stderr.decode(errors="replace") if isinstance(e.stderr, bytes) else (e.stderr or "")
        return {"ok": False, "error": True, "why": "超過 5 分鐘沒做完", "tools": tools.strip()}
    answer, tools = r.stdout.strip(), r.stderr.strip()
    rec = {"ok": True, "error": False, "why": "", "answer": answer, "tools": tools}
    if r.returncode != 0:             # 程式出錯（金鑰、端點、額度），不是助理答錯，不算分
        rec.update(ok=False, error=True, why="bot.py 出錯：" + (tools.splitlines() or ["?"])[-1])
    elif "file" in case:              # 先看檔案：看它做了什麼
        found = [f for f in home.glob(case["file"]) if f.is_file()]
        if not any(case.get("contains", "") in f.read_text(encoding="utf-8", errors="replace") for f in found):
            rec.update(ok=False, why=f"{case['file']} 裡沒有「{case.get('contains', '')}」" if found else f"找不到 {case['file']}")
    if rec["ok"] and "rubric" in case:   # 檔案那關過了才請評審，省一次錢
        try:
            rec["ok"], rec["why"] = judge(case, answer, tools, leftovers(home))
        except Exception as e:
            rec.update(ok=False, error=True, why=f"評審出錯：{e}")
    shutil.rmtree(home)
    rec["why"] = rec["why"].replace("\n", " ") or "檔案檢查通過"
    return rec

def main():
    k = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    try:
        cases = json.loads((HERE / "evals.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:     # 最常見：最後一題後面多一個逗號、少一個引號
        sys.exit(f"evals.json 第 {e.lineno} 行附近寫錯了：{e.msg}")
    for case in cases:                    # 沒寫判法、欄位名打錯的題，一律先擋下來
        extra = set(case) - {"name", "task", "files", "file", "contains", "rubric"}
        if extra or "name" not in case or "task" not in case or not ("file" in case or "rubric" in case):
            sys.exit(f"這一題要有 name、task，再加 file 或 rubric（不認得：{', '.join(extra) or '無'}）：{case}")
    RUNS.mkdir(exist_ok=True)
    log = RUNS / (time.strftime("%m%d-%H%M%S") + ".jsonl")
    some = every = errors = 0
    for case in cases:
        oks = []
        for i in range(k):
            rec = trial(case)
            mark = "出錯，不算" if rec["error"] else ("過" if rec["ok"] else "不過")
            print(f"{case['name']} 第 {i + 1} 次：{mark}　{rec['why'][:80]}")
            with open(log, "a", encoding="utf-8") as f:
                f.write(json.dumps(dict(rec, name=case["name"], try_no=i + 1), ensure_ascii=False) + "\n")
            if rec["error"]:
                errors += 1
            else:
                oks.append(rec["ok"])
        some += any(oks)
        every += len(oks) == k and all(oks)   # 有一次出錯、沒跑滿 k 次的題，不算每次都過
        print(f"  → {case['name']}：{sum(oks)}/{len(oks)}\n")
    if k == 1:
        print(f"共 {len(cases)} 題，過了 {every} 題")
    else:
        print(f"共 {len(cases)} 題：至少過一次 {some} 題，{k} 次都過 {every} 題")
    if errors:
        print(f"另有 {errors} 次是程式出錯（端點、金鑰、超時），沒算進去，晚一點再跑一次")
    print(f"每一次的回答、工具紀錄、理由：{log.relative_to(HERE).as_posix()}")


if __name__ == "__main__":
    main()
