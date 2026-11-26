"""Small-business FAQ chatbot server (standard library only).

Run:  python app.py            -> open http://localhost:8000
Env:  ANTHROPIC_API_KEY=...    (optional, enables Claude answers)
      KB_PATH=data/faq.md      (knowledge base file)
      BUSINESS_NAME="Sunrise Bakery"
"""
from __future__ import annotations

import csv
import json
import os
import re
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from llm import answer
from rag import Retriever, load_sections

ROOT = Path(__file__).parent
KB_PATH = os.environ.get("KB_PATH", str(ROOT / "data" / "faq.md"))
BUSINESS = os.environ.get("BUSINESS_NAME", "Sunrise Bakery")
LEADS_FILE = ROOT / "leads.csv"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_BODY = 10_000

retriever = Retriever(load_sections(KB_PATH))


def save_lead(name: str, email: str, message: str) -> None:
    """Automation step: every lead is appended to leads.csv (easy to import
    into Google Sheets, a CRM, or forward with Zapier / n8n)."""
    new = not LEADS_FILE.exists()
    with LEADS_FILE.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["timestamp_utc", "name", "email", "message"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    name, email, message])


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str = "application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: dict):
        self._send(code, json.dumps(obj).encode())

    def _read_json(self) -> dict | None:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            return None
        try:
            data = json.loads(self.rfile.read(length))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, (ROOT / "static" / "index.html").read_bytes(),
                       "text/html; charset=utf-8")
        elif self.path == "/health":
            self._json(200, {"status": "ok", "sections": len(retriever.sections)})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        data = self._read_json()
        if data is None:
            return self._json(400, {"error": "send a JSON body"})

        if self.path == "/chat":
            q = str(data.get("message", "")).strip()[:500]
            if not q:
                return self._json(400, {"error": "message is required"})
            return self._json(200, answer(q, retriever.search(q), BUSINESS))

        if self.path == "/lead":
            name = str(data.get("name", "")).strip()[:100]
            email = str(data.get("email", "")).strip()[:200]
            msg = str(data.get("message", "")).strip()[:1000]
            if not name or not EMAIL_RE.match(email):
                return self._json(400, {"error": "valid name and email required"})
            save_lead(name, email, msg)
            return self._json(200, {"ok": True})

        self._json(404, {"error": "not found"})

    def log_message(self, fmt, *args):  # quieter console
        print(f"[{self.log_date_time_string()}] {fmt % args}")


def main():
    port = int(os.environ.get("PORT", 8000))
    mode = "Claude" if os.environ.get("ANTHROPIC_API_KEY") else "offline"
    print(f"{BUSINESS} bot running on http://localhost:{port}  (mode: {mode})")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
