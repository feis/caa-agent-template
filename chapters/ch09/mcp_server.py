#!/usr/bin/env python3
"""mcp_server.py：一支最小的 MCP 伺服器，只有一個查時間的工具，只用標準函式庫（教學版）。

第 9 章課堂發的檔。它自己不會動，是 bot.py 用子行程叫起來的：

    export BOT_MCP="python3 mcp_server.py"
    python3 bot.py ask "現在幾點"

也可以手動餵它一行 JSON-RPC 訊息，看它回什麼：

    echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python3 mcp_server.py

不連網路、不需要金鑰。stdio 傳輸就是「標準輸入進來一則、標準輸出回去一則」。
"""

import json, sys
from datetime import datetime

def get_current_time():                          # 工具本體：一個普通的函式
    return datetime.now().strftime("%Y-%m-%d %H:%M")

def ok(request, result):                         # JSON-RPC 2.0 的成功回應
    return {"jsonrpc": "2.0", "id": request["id"], "result": result}

def handle(request):
    method = request.get("method")
    if method == "initialize":                   # 握手：先講好照哪一版協定講話
        return ok(request, {"protocolVersion": "2025-11-25",
                            "capabilities": {"tools": {}},
                            "serverInfo": {"name": "mini-mcp", "version": "0.1"}})
    if method == "tools/list":                   # 回報有哪些工具
        return ok(request, {"tools": [{"name": "get_current_time",
                                       "description": "取得現在的日期與時間",
                                       "inputSchema": {"type": "object",
                                                       "properties": {}}}]})
    if method == "tools/call":
        p = request["params"]
        text = {"get_current_time": get_current_time}[p["name"]](
            **p.get("arguments", {}))            # 名字對到函式，執行它
        return ok(request, {"content": [{"type": "text", "text": text}]})

# stdio 傳輸：一行一則 JSON-RPC 訊息
for line in sys.stdin:
    resp = handle(json.loads(line))
    if resp is not None:                         # 通知沒有 id，不必回話
        print(json.dumps(resp), flush=True)