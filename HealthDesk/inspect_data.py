"""
Look inside HealthDesk's stored data without writing any SQL.

Usage (from the project folder):
    .venv\\Scripts\\python.exe inspect_data.py              # overview of everything
    .venv\\Scripts\\python.exe inspect_data.py users        # registered accounts
    .venv\\Scripts\\python.exe inspect_data.py corpus       # documents in data/corpus
    .venv\\Scripts\\python.exe inspect_data.py chunks       # every passage the search uses
    .venv\\Scripts\\python.exe inspect_data.py chunks malaria   # passages from one document
    .venv\\Scripts\\python.exe inspect_data.py index        # cached embedding files

Read-only: this script never changes any file.
"""

from __future__ import annotations

import pickle
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

DATA = ROOT / "data"
USERS_DB = DATA / "users.sqlite3"
CORPUS = DATA / "corpus"
INDEX = DATA / "index"


def show_users() -> None:
    print(f"\nACCOUNTS  ->  {USERS_DB}")
    if not USERS_DB.exists():
        print("  (no database yet: it is created when the first account registers)")
        return
    # Open read-only so inspection can never modify the file.
    conn = sqlite3.connect(f"file:{USERS_DB.as_posix()}?mode=ro", uri=True)
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(users)")]
        print(f"  table 'users' columns: {', '.join(cols)}")
        rows = conn.execute("SELECT id, email, display_name, created_at FROM users ORDER BY id").fetchall()
    finally:
        conn.close()
    print(f"  {len(rows)} account(s)  (password_hash and salt are hidden on purpose)\n")
    print(f"  {'id':>3}  {'email':<34} {'name':<20} created (UTC)")
    for r in rows:
        print(f"  {r[0]:>3}  {r[1]:<34} {r[2]:<20} {r[3][:19]}")


def show_corpus() -> None:
    from ingest import _parse_front_matter

    files = sorted(CORPUS.glob("*.md"))
    print(f"\nCORPUS  ->  {CORPUS}")
    print(f"  {len(files)} document(s)\n")
    print(f"  {'file':<26} {'title':<36} source")
    for f in files:
        meta, _ = _parse_front_matter(f.read_text(encoding="utf-8"))
        url = meta.get("source_url", "") or "(none)"
        print(f"  {f.name:<26} {meta.get('title', '')[:35]:<36} {url}")


def show_chunks(doc_filter: str | None) -> None:
    from ingest import load_chunks

    chunks = load_chunks()
    if doc_filter:
        chunks = [c for c in chunks if doc_filter.lower() in c.doc_id.lower()]
    print(f"\nPASSAGES (chunks) built from data/corpus  ->  {len(chunks)} shown\n")
    for c in chunks:
        sourced = "sourced" if c.source_url.lower().startswith("http") else "NO SOURCE"
        print(f"  [{c.chunk_id}]  {c.doc_title} > {c.section}  ({len(c.text.split())} words, {sourced})")
        print(f"     {c.text[:160]}{'...' if len(c.text) > 160 else ''}\n")


def show_index() -> None:
    print(f"\nEMBEDDING CACHE  ->  {INDEX}")
    files = sorted(INDEX.glob("*.pkl")) if INDEX.exists() else []
    if not files:
        print("  (empty: created the first time the server or the evaluation runs)")
        return
    for f in files:
        with f.open("rb") as fh:
            data = pickle.load(fh)
        m = data["matrix"]
        print(f"  {f.name}: {m.shape[0]} passages x {m.shape[1]} numbers each, {f.stat().st_size // 1024} KB")
    print("\n  Safe to delete; it is rebuilt automatically on the next start.")


def main() -> None:
    what = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
    if what in ("users", "all"):
        show_users()
    if what in ("corpus", "all"):
        show_corpus()
    if what == "chunks":
        show_chunks(sys.argv[2] if len(sys.argv) > 2 else None)
    if what in ("index", "all"):
        show_index()
    if what not in ("users", "corpus", "chunks", "index", "all"):
        print(__doc__)


if __name__ == "__main__":
    main()
