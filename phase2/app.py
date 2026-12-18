# Local-only server: Python standard library; no external APIs or dependencies.
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from dialogue import answer
ROOT = Path(__file__).resolve().parent
SESSIONS: dict[str, dict] = {}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/index.html"):
            self.send_error(404); return
        body = (ROOT / "index.html").read_bytes()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        if self.path != "/chat": self.send_error(404); return
        try:
            n = min(int(self.headers.get("Content-Length", "0")), 16384)
            data = json.loads(self.rfile.read(n))
            sid = str(data.get("session_id", "local"))[:80]
            result = answer(str(data.get("message", ""))[:2000], SESSIONS.setdefault(sid, {}))
            body = json.dumps(result, ensure_ascii=False).encode("utf-8"); status = 200
        except Exception as exc:
            body = json.dumps({"answer": str(exc), "intent": "error", "explanation": []}).encode("utf-8"); status = 500
        self.send_response(status); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, fmt, *args): print("[local] " + fmt % args)

if __name__ == "__main__":
    host, port = "127.0.0.1", 8765
    print(f"Phase 2 local assistant: http://{host}:{port}")
    print("No AI API or external network requests are used.")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
