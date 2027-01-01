import http.server


class Board(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = "hello"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())


server = http.server.ThreadingHTTPServer(("127.0.0.1", 5250), Board)
print("http://127.0.0.1:5250/")
server.serve_forever()
