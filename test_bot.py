import json
import os
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.pop("ANTHROPIC_API_KEY", None)  # tests run in offline mode

from rag import Retriever, load_sections, tokenize  # noqa: E402
import llm  # noqa: E402

KB = ROOT / "faq.md"


def retriever():
    return Retriever(load_sections(KB))


def test_sections_loaded():
    secs = load_sections(KB)
    assert len(secs) == 9
    assert secs[0].title == "Opening hours"


def test_tokenize_stems_and_drops_stopwords():
    assert tokenize("What are the cakes?") == ["cake"]


def test_search_finds_right_section():
    r = retriever()
    cases = {
        "What time do you open on Sunday?": "Opening hours",
        "Do you deliver to my house?": "Delivery",
        "Can I get an eggless cake?": "Eggless and vegan options",
        "Can I cancel my order and get a refund?": "Refunds and cancellations",
        "Does it contain nuts?": "Allergens",
        "Can I pay with PayPal?": "Payment methods",
        "Where can I park?": "Location and parking",
    }
    for q, expected in cases.items():
        hits = r.search(q)
        assert hits, q
        assert hits[0][1].title == expected, (q, hits[0][1].title)


def test_unrelated_question_returns_fallback():
    r = retriever()
    out = llm.answer("Who won the football match?", r.search("Who won the football match?"))
    assert out["mode"] == "no-match"


def test_offline_answer_uses_section_text():
    r = retriever()
    out = llm.answer("Do you deliver?", r.search("Do you deliver?"))
    assert out["mode"] == "offline"
    assert "10 km" in out["answer"]


def _post(port, path, obj):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_http_endpoints(tmp_path, monkeypatch):
    import app
    monkeypatch.setattr(app, "LEADS_FILE", tmp_path / "leads.csv")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as r:
            assert json.load(r)["sections"] == 9
        code, body = _post(port, "/chat", {"message": "Sunday hours?"})
        assert code == 200 and "Sunday" in body["answer"]
        code, _ = _post(port, "/chat", {"message": ""})
        assert code == 400
        code, _ = _post(port, "/lead", {"name": "Ravi", "email": "bad"})
        assert code == 400
        code, body = _post(port, "/lead", {"name": "Ravi", "email": "ravi@example.com", "message": "cake"})
        assert code == 200 and body["ok"]
        rows = (tmp_path / "leads.csv").read_text().splitlines()
        assert len(rows) == 2 and "ravi@example.com" in rows[1]
    finally:
        srv.shutdown()
