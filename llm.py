"""Answer generation.

If ANTHROPIC_API_KEY is set, Claude writes a natural answer using ONLY the
retrieved sections. Without a key, the bot still works in "offline mode" and
returns the best-matching section directly, so the demo runs for free.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
MODEL = os.environ.get("CLAUDE_MODEL", "claude-haiku-4-5")

SYSTEM_PROMPT = """You are the friendly customer assistant for {business}.
Answer ONLY using the information inside <context>. If the answer is not there,
say you are not sure and suggest the customer contact the shop directly.
Keep answers short (1-3 sentences). Never invent prices, times or policies."""

FALLBACK = ("Sorry, I don't have that information. "
            "Please contact the shop directly and our team will help you.")


def build_context(hits) -> str:
    return "\n\n".join(f"## {sec.title}\n{sec.body}" for _, sec in hits)


def answer(question: str, hits, business: str = "the business") -> dict:
    if not hits:
        return {"answer": FALLBACK, "mode": "no-match", "sources": []}

    sources = [sec.title for _, sec in hits]
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return {"answer": hits[0][1].body, "mode": "offline", "sources": sources[:1]}

    payload = {
        "model": MODEL,
        "max_tokens": 300,
        "system": SYSTEM_PROMPT.format(business=business),
        "messages": [{
            "role": "user",
            "content": f"<context>\n{build_context(hits)}\n</context>\n\nQuestion: {question}",
        }],
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode(),
        headers={
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
        text = "".join(b.get("text", "") for b in data.get("content", []))
        return {"answer": text.strip() or FALLBACK, "mode": "claude", "sources": sources}
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        # Graceful degradation: never leave the customer without an answer
        return {"answer": hits[0][1].body, "mode": f"offline (API error: {exc})",
                "sources": sources[:1]}
