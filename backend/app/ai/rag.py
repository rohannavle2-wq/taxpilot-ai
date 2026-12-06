"""Lightweight local vector store: TF-IDF + cosine similarity in pure Python.

Deliberately dependency-free and deterministic — the same question retrieves
the same passages on every machine, which matters when the answer is cited
back to a taxpayer. Swappable for FAISS/sqlite-vec without changing the
interface (`Retriever.search`).
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from app.ai.corpus import CORPUS, SourceDoc

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "of", "to", "in", "on", "for", "and",
    "or", "my", "me", "i", "what", "how", "do", "does", "can", "you", "tell", "about",
    "if", "it", "this", "that", "with", "be", "at", "by", "from", "as", "will", "should",
    "please", "explain", "give", "want", "need", "there", "their", "have", "has",
}

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS and len(t) > 1]


@dataclass
class Retrieved:
    doc: SourceDoc
    score: float


class Retriever:
    def __init__(self, docs: tuple[SourceDoc, ...] = CORPUS):
        self.docs = docs
        self.doc_tokens = [Counter(tokenize(d.text + " " + d.title + " " + " ".join(d.tags))) for d in docs]
        self.df: Counter[str] = Counter()
        for tokens in self.doc_tokens:
            for term in tokens:
                self.df[term] += 1
        self.n = max(1, len(docs))
        self.doc_vectors = [self._weigh(tokens) for tokens in self.doc_tokens]

    def _idf(self, term: str) -> float:
        return math.log((self.n + 1) / (self.df.get(term, 0) + 1)) + 1.0

    def _weigh(self, tokens: Counter[str]) -> dict[str, float]:
        total = sum(tokens.values()) or 1
        vector: dict[str, float] = {}
        for term, count in tokens.items():
            tf = count / total
            vector[term] = tf * self._idf(term)
        norm = math.sqrt(sum(v * v for v in vector.values())) or 1.0
        return {k: v / norm for k, v in vector.items()}

    def search(self, query: str, k: int = 3, min_score: float = 0.02) -> list[Retrieved]:
        query_vector = self._weigh(Counter(tokenize(query)))
        scored: list[Retrieved] = []
        for doc, vector in zip(self.docs, self.doc_vectors):
            score = sum(query_vector.get(term, 0.0) * weight for term, weight in vector.items())
            if score >= min_score:
                scored.append(Retrieved(doc=doc, score=round(score, 4)))
        return sorted(scored, key=lambda r: r.score, reverse=True)[:k]


_retriever: Retriever | None = None


def retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever


def build_context(query: str, k: int = 3) -> tuple[str, list[dict]]:
    """Return (prompt context block, citation list) for the model."""
    hits = retriever().search(query, k=k)
    if not hits:
        return (
            "No verified source in the corpus matches this question.",
            [],
        )
    blocks = []
    citations = []
    for index, hit in enumerate(hits, start=1):
        blocks.append(
            f"[{index}] {hit.doc.title} — {hit.doc.publisher}\n"
            f"URL: {hit.doc.url}\n{hit.doc.text}"
        )
        citations.append({"title": f"{hit.doc.title} — {hit.doc.publisher}", "url": hit.doc.url})
    return "\n\n".join(blocks), citations
