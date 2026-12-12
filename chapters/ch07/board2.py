import http.server
import json

STATES = {"docs": "done", "writer": "working", "tester": "blocked"}


class Board(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api"):
            body = json.dumps(STATES, ensure_ascii=False)
            kind = "application/json"
        else:
            body = "hello"
            kind = "text/plain; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body.encode())


server = http.server.ThreadingHTTPServer(("127.0.0.1", 5250), Board)
print("http://127.0.0.1:5250/")
server.serve_forever()
