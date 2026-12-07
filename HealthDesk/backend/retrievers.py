"""
Four retrievers, deliberately layered so the thesis has an ablation table:

  1. KeywordOverlapRetriever  - the original prototype scorer. This is the baseline
                                you are trying to beat. Keep it.
  2. BM25Retriever            - classic sparse ranking, pure Python, no deps.
  3. DenseRetriever           - sentence-transformers + cosine similarity.
  4. HybridRetriever          - reciprocal rank fusion over BM25 + dense.

All of them expose the same interface:  .search(query, k) -> list[Hit]
so eval/run_eval.py can loop over them without special-casing.
"""

from __future__ import annotations

import math
import pickle
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ingest import Chunk, load_chunks

INDEX_DIR = Path(__file__).resolve().parent.parent / "data" / "index"

STOPWORDS = {
    "the", "is", "are", "a", "an", "of", "to", "and", "for", "in", "on", "with",
    "how", "what", "when", "why", "do", "does", "did", "i", "my", "me", "can",
    "could", "should", "would", "it", "its", "this", "that", "these", "those",
    "be", "been", "being", "have", "has", "had", "was", "were", "will", "about",
    "you", "your", "am", "if", "or", "but", "at", "as", "by", "from", "there",
    "any", "some", "get", "got", "much", "many", "more", "most", "very",
}


def tokenize(text: str) -> list[str]:
    return [
        w
        for w in re.sub(r"[^a-z0-9\s]", " ", text.lower()).split()
        if len(w) > 1 and w not in STOPWORDS
    ]


@dataclass
class Hit:
    chunk: Chunk
    score: float
    rank: int = 0


class BaseRetriever:
    name = "base"

    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks

    def search(self, query: str, k: int = 5) -> list[Hit]:
        raise NotImplementedError

    @staticmethod
    def _rank(scored: list[tuple[Chunk, float]], k: int) -> list[Hit]:
        scored = [(c, s) for c, s in scored if s > 0]
        scored.sort(key=lambda x: -x[1])
        return [Hit(chunk=c, score=s, rank=i + 1) for i, (c, s) in enumerate(scored[:k])]


class KeywordOverlapRetriever(BaseRetriever):
    """Reimplementation of the prototype's retrieve(): fraction of query tokens
    present in the chunk. No term weighting, no length normalisation."""

    name = "keyword_overlap"

    def __init__(self, chunks):
        super().__init__(chunks)
        self._sets = [set(tokenize(c.embed_text)) for c in chunks]

    def search(self, query: str, k: int = 5) -> list[Hit]:
        q = tokenize(query)
        if not q:
            return []
        scored = [
            (c, sum(1 for t in q if t in s) / len(q))
            for c, s in zip(self.chunks, self._sets)
        ]
        return self._rank(scored, k)


class BM25Retriever(BaseRetriever):
    name = "bm25"

    def __init__(self, chunks, k1: float = 1.5, b: float = 0.75):
        super().__init__(chunks)
        self.k1, self.b = k1, b
        self.docs = [tokenize(c.embed_text) for c in chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.lens = [len(d) for d in self.docs]
        self.avg_len = sum(self.lens) / max(len(self.lens), 1)
        df = Counter()
        for d in self.docs:
            df.update(set(d))
        n = len(self.docs)
        self.idf = {
            t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()
        }

    def search(self, query: str, k: int = 5) -> list[Hit]:
        q = tokenize(query)
        if not q:
            return []
        scored = []
        for i, chunk in enumerate(self.chunks):
            tf, dl, s = self.tf[i], self.lens[i], 0.0
            for t in q:
                f = tf.get(t, 0)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * dl / self.avg_len)
                s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / denom
            scored.append((chunk, s))
        return self._rank(scored, k)


class DenseRetriever(BaseRetriever):
    """Requires: pip install sentence-transformers
    Embeddings are cached to data/index/dense.pkl so startup is fast and the
    numbers in your paper are reproducible."""

    name = "dense"

    def __init__(self, chunks, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        super().__init__(chunks)
        from sentence_transformers import SentenceTransformer  # lazy import

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.matrix = self._load_or_build()

    def _cache_path(self) -> Path:
        safe = re.sub(r"[^a-zA-Z0-9]+", "_", self.model_name)
        return INDEX_DIR / f"dense_{safe}_{len(self.chunks)}.pkl"

    def _load_or_build(self):
        import numpy as np

        path = self._cache_path()
        if path.exists():
            with path.open("rb") as f:
                cached = pickle.load(f)
            if cached["ids"] == [c.chunk_id for c in self.chunks]:
                return cached["matrix"]
        texts = [c.embed_text for c in self.chunks]
        matrix = self.model.encode(
            texts, normalize_embeddings=True, show_progress_bar=True
        )
        matrix = np.asarray(matrix, dtype="float32")
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as f:
            pickle.dump({"ids": [c.chunk_id for c in self.chunks], "matrix": matrix}, f)
        return matrix

    def search(self, query: str, k: int = 5) -> list[Hit]:
        import numpy as np

        qv = self.model.encode([query], normalize_embeddings=True)
        sims = (self.matrix @ np.asarray(qv, dtype="float32").T).ravel()
        order = np.argsort(-sims)[:k]
        return [
            Hit(chunk=self.chunks[i], score=float(sims[i]), rank=r + 1)
            for r, i in enumerate(order)
        ]


class HybridRetriever(BaseRetriever):
    """Reciprocal rank fusion. Fuses ranks, not scores, so BM25's unbounded
    scores and cosine's [-1,1] range never need calibrating against each other."""

    name = "hybrid_rrf"

    def __init__(self, chunks, retrievers: list[BaseRetriever], rrf_k: int = 60):
        super().__init__(chunks)
        self.retrievers = retrievers
        self.rrf_k = rrf_k

    def search(self, query: str, k: int = 5) -> list[Hit]:
        fused: dict[str, float] = {}
        seen: dict[str, Chunk] = {}
        for r in self.retrievers:
            for hit in r.search(query, k=max(k * 3, 10)):
                fused[hit.chunk.chunk_id] = fused.get(hit.chunk.chunk_id, 0.0) + 1.0 / (
                    self.rrf_k + hit.rank
                )
                seen[hit.chunk.chunk_id] = hit.chunk
        ordered = sorted(fused.items(), key=lambda x: -x[1])[:k]
        return [
            Hit(chunk=seen[cid], score=score, rank=i + 1)
            for i, (cid, score) in enumerate(ordered)
        ]


def build_all(chunks: list[Chunk] | None = None, include_dense: bool = True) -> dict:
    chunks = chunks or load_chunks()
    out: dict[str, BaseRetriever] = {
        "keyword_overlap": KeywordOverlapRetriever(chunks),
        "bm25": BM25Retriever(chunks),
    }
    if include_dense:
        try:
            dense = DenseRetriever(chunks)
            out["dense"] = dense
            out["hybrid_rrf"] = HybridRetriever(chunks, [out["bm25"], dense])
        except ImportError:
            print("[retrievers] sentence-transformers not installed; sparse only.")
    return out


if __name__ == "__main__":
    rs = build_all(include_dense=False)
    q = "is pcos linked to diabetes"
    for name, r in rs.items():
        print(f"\n--- {name}: {q}")
        for h in r.search(q, k=3):
            print(f"  {h.score:6.3f}  {h.chunk.chunk_id}")
