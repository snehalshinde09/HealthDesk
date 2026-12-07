"""
Postgres + pgvector layer.

Two things live here:

  1. `seed()` - chunk the corpus, embed once, write to the `chunks` table.
  2. `PgVectorRetriever` - the same interface as the in-memory retrievers, but
     the nearest-neighbour search happens in the database.

Why both a pgvector retriever and an in-memory one? Because they should return
identical results, and `python backend/db.py --parity` checks that they do. If
they diverge, either the seed is stale or the SQL is wrong, and you want to find
that out from a test rather than from a wrong answer in a demo.

At your corpus size the in-memory path will be faster. Postgres is here because
the application needs a database anyway, because the deck promises a vector
store, and because "our retrieval runs in Postgres" is a scalable design you can
defend. Not because 800 rows need it.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ingest import Chunk, load_chunks          # noqa: E402
from retrievers import BaseRetriever, Hit      # noqa: E402

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://healthdesk:healthdesk_dev@localhost:5433/healthdesk"
)


def connect():
    """Opens a connection with pgvector type adaptation registered.

    Without register_vector, psycopg sends the embedding as a string and
    Postgres rejects it. This is the single most common pgvector setup error.
    """
    import psycopg
    from pgvector.psycopg import register_vector

    conn = psycopg.connect(DATABASE_URL)
    register_vector(conn)
    return conn


def _embedder():
    from sentence_transformers import SentenceTransformer

    name = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    return SentenceTransformer(name)


def seed(corpus_dir: Path | None = None, truncate: bool = True) -> int:
    """Embeds every chunk and writes it to Postgres. Idempotent: chunk_id is the
    primary key, so re-running updates rather than duplicating."""
    chunks: list[Chunk] = load_chunks(corpus_dir) if corpus_dir else load_chunks()
    if not chunks:
        raise SystemExit("No chunks found. Is data/corpus/ populated?")

    model = _embedder()
    print(f"Embedding {len(chunks)} chunks with {model.get_sentence_embedding_dimension()} dims...")
    vectors = model.encode(
        [c.embed_text for c in chunks], normalize_embeddings=True, show_progress_bar=True
    )

    with connect() as conn, conn.cursor() as cur:
        if truncate:
            cur.execute("truncate table chunks")
        for chunk, vec in zip(chunks, vectors):
            cur.execute(
                """
                insert into chunks (chunk_id, doc_id, doc_title, section, text,
                                    source_name, source_url, topic, priority, embedding)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                on conflict (chunk_id) do update set
                    doc_title = excluded.doc_title,
                    section   = excluded.section,
                    text      = excluded.text,
                    source_url = excluded.source_url,
                    embedding = excluded.embedding
                """,
                (
                    chunk.chunk_id, chunk.doc_id, chunk.doc_title, chunk.section,
                    chunk.text, chunk.source_name, chunk.source_url, chunk.topic,
                    chunk.priority, vec,
                ),
            )
        conn.commit()
    print(f"Seeded {len(chunks)} chunks into Postgres.")
    return len(chunks)


class PgVectorRetriever(BaseRetriever):
    """Dense retrieval via pgvector.

    `<=>` is the cosine DISTANCE operator, so similarity is 1 - distance.
    Because embeddings are L2-normalised at write and query time, that value is
    true cosine similarity in [-1, 1], which is what makes a single global
    threshold meaningful across queries.
    """

    name = "pgvector"

    def __init__(self, model=None):
        self.model = model or _embedder()
        self.conn = connect()

    def search(self, query: str, k: int = 5) -> list[Hit]:
        qv = self.model.encode([query], normalize_embeddings=True)[0]
        with self.conn.cursor() as cur:
            cur.execute(
                """
                select chunk_id, doc_id, doc_title, section, text,
                       source_name, source_url, topic, priority,
                       1 - (embedding <=> %s) as similarity
                from chunks
                order by embedding <=> %s
                limit %s
                """,
                (qv, qv, k),
            )
            rows = cur.fetchall()

        return [
            Hit(
                chunk=Chunk(
                    chunk_id=r[0], doc_id=r[1], doc_title=r[2], section=r[3],
                    text=r[4], source_name=r[5] or "", source_url=r[6] or "",
                    topic=r[7] or "", priority=r[8] or "",
                ),
                score=float(r[9]),
                rank=i + 1,
            )
            for i, r in enumerate(rows)
        ]

    def keyword_search(self, query: str, k: int = 5) -> list[Hit]:
        """Postgres full-text ranking, the sparse half of hybrid retrieval.
        ts_rank is not BM25, but it applies IDF-like weighting and length
        normalisation, which is the property that matters here."""
        with self.conn.cursor() as cur:
            cur.execute(
                """
                select chunk_id, doc_id, doc_title, section, text,
                       source_name, source_url, topic, priority,
                       ts_rank(tsv, websearch_to_tsquery('english', %s)) as rank
                from chunks
                where tsv @@ websearch_to_tsquery('english', %s)
                order by rank desc
                limit %s
                """,
                (query, query, k),
            )
            rows = cur.fetchall()
        return [
            Hit(
                chunk=Chunk(chunk_id=r[0], doc_id=r[1], doc_title=r[2], section=r[3],
                            text=r[4], source_name=r[5] or "", source_url=r[6] or "",
                            topic=r[7] or "", priority=r[8] or ""),
                score=float(r[9]), rank=i + 1,
            )
            for i, r in enumerate(rows)
        ]


def parity_check(k: int = 3) -> None:
    """Confirms the database path and the in-memory path agree. A mismatch means
    the seed is stale or the SQL is wrong."""
    from retrievers import DenseRetriever

    queries = [
        "is pcos linked to diabetes",
        "at what age should mammograms start",
        "how many minutes of exercise per week",
        "I have crushing chest pain",
    ]
    model = _embedder()
    mem = DenseRetriever(load_chunks(), model_name=os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"))
    pg = PgVectorRetriever(model=model)

    failures = 0
    for q in queries:
        a = [h.chunk.chunk_id for h in mem.search(q, k)]
        b = [h.chunk.chunk_id for h in pg.search(q, k)]
        ok = a == b
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'}  {q}")
        if not ok:
            print(f"      memory:   {a}")
            print(f"      postgres: {b}")
    print(f"\n{len(queries) - failures}/{len(queries)} queries agree.")
    if failures:
        raise SystemExit("Parity check failed. Re-run seed, or check the SQL.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Seed or verify the vector store.")
    ap.add_argument("--seed", action="store_true", help="chunk, embed, write to Postgres")
    ap.add_argument("--parity", action="store_true", help="compare pgvector vs in-memory")
    ap.add_argument("--query", type=str, help="one-off search against Postgres")
    args = ap.parse_args()

    if args.seed:
        seed()
    if args.parity:
        parity_check()
    if args.query:
        for h in PgVectorRetriever().search(args.query, k=5):
            print(f"{h.score:.3f}  {h.chunk.chunk_id}")
            print(f"        {h.chunk.text[:110]}...")
    if not any([args.seed, args.parity, args.query]):
        ap.print_help()
