import http.server
import html, json
import threading
import time

STATES = {"writer": "working", "tester": "blocked", "docs": "done"}
COLORS = {"working": "#2b8a3e", "blocked": "#e03131", "done": "#1971c2",
          "idle": "#868e96", "unknown": "#adb5bd"}


class Board(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api"):
            body = json.dumps(STATES, ensure_ascii=False)
            kind = "application/json"
        else:
            order = sorted(STATES, key=lambda n: STATES[n] != "done")
            rows = "".join(
                f'<p><span style="color:{COLORS.get(STATES[n], "#adb5bd")}">●</span> {html.escape(n)}　{STATES[n]}</p>'
                for n in order)
            body = f'<meta http-equiv="refresh" content="3"><meta name="viewport" content="width=device-width">{rows}'
            kind = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body.encode())


server = http.server.ThreadingHTTPServer(("127.0.0.1", 5250), Board)
threading.Thread(target=server.serve_forever, daemon=True).start()
print("http://127.0.0.1:5250/")
while True:
    STATES["writer"] = "working"
    time.sleep(3)
    STATES["writer"] = "done"
    time.sleep(3)
