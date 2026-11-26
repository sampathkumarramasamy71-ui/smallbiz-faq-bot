"""Tiny retrieval engine (TF-IDF + cosine similarity), standard library only.

Splits a markdown knowledge base into sections (one per '## ' heading) and
returns the sections most relevant to a user question.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

STOPWORDS = {
    "a", "an", "the", "is", "are", "am", "do", "does", "did", "you", "your", "we",
    "our", "i", "me", "my", "to", "of", "in", "on", "for", "and", "or", "it",
    "can", "what", "when", "where", "how", "which", "who", "be", "at", "with",
    "have", "has", "any", "there", "this", "that", "please", "tell", "about",
}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for w in words:
        if w in STOPWORDS:
            continue
        # very light stemming so "cakes" matches "cake", "opening" matches "open"
        if len(w) > 5 and w.endswith("ing"):
            w = w[:-3]
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


@dataclass
class Section:
    title: str
    body: str

    @property
    def text(self) -> str:
        return f"{self.title}\n{self.body}"


def load_sections(path: str | Path) -> list[Section]:
    raw = Path(path).read_text(encoding="utf-8")
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    sections: list[Section] = []
    title, lines = None, []
    for line in raw.splitlines():
        if line.startswith("## "):
            if title:
                sections.append(Section(title, "\n".join(lines).strip()))
            title, lines = line[3:].strip(), []
        elif title is not None:
            lines.append(line)
    if title:
        sections.append(Section(title, "\n".join(lines).strip()))
    return sections


class Retriever:
    def __init__(self, sections: list[Section]):
        if not sections:
            raise ValueError("Knowledge base has no '## ' sections")
        self.sections = sections
        # title words count double: headings are strong signals
        docs = [tokenize(s.title) * 2 + tokenize(s.body) for s in sections]
        n = len(docs)
        df = Counter(t for d in docs for t in set(d))
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
        self.vectors = [self._vec(d) for d in docs]

    def _vec(self, tokens: list[str]) -> dict[str, float]:
        tf = Counter(tokens)
        v = {t: c * self.idf.get(t, 0.0) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def search(self, query: str, k: int = 2, min_score: float = 0.05):
        q = self._vec(tokenize(query))
        scored = [
            (sum(q.get(t, 0.0) * w for t, w in vec.items()), sec)
            for vec, sec in zip(self.vectors, self.sections)
        ]
        scored.sort(key=lambda x: x[0], reverse=True)
        return [(round(s, 3), sec) for s, sec in scored[:k] if s >= min_score]
