#!/usr/bin/env python3
"""
Setup verification. Run this after Step 1 and after every corpus edit.

    python verify_setup.py

Three groups of checks:

  LAYOUT   are the files where the runbook says they should be
  DEPS     is the venv active and are the packages importable
  CORPUS   is every document well-formed, provenanced, and chunkable

Exit code is 0 only if there are no failures. Warnings do not fail the run, but
every warning is something a reviewer could ask about.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / "data" / "corpus"

GREEN, RED, YELLOW, DIM, RESET = "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"


def _enable_colour() -> bool:
    """Windows consoles older than Windows Terminal do not interpret ANSI codes
    and would print literal escape sequences. Try to switch the console into
    virtual-terminal mode; if that fails, run without colour."""
    import os

    if not sys.stdout.isatty():
        return False
    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        # -11 is STD_OUTPUT_HANDLE, 0x0004 is ENABLE_VIRTUAL_TERMINAL_PROCESSING
        return bool(kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7))
    except Exception:  # noqa: BLE001
        return False


if not _enable_colour():
    GREEN = RED = YELLOW = DIM = RESET = ""

fails: list[str] = []
warns: list[str] = []


def ok(msg: str) -> None:
    print(f"  {GREEN}PASS{RESET}  {msg}")


def fail(msg: str, fix: str = "") -> None:
    print(f"  {RED}FAIL{RESET}  {msg}")
    if fix:
        print(f"        {DIM}fix: {fix}{RESET}")
    fails.append(msg)


def warn(msg: str, fix: str = "") -> None:
    print(f"  {YELLOW}WARN{RESET}  {msg}")
    if fix:
        print(f"        {DIM}{fix}{RESET}")
    warns.append(msg)


# ---------------------------------------------------------------- LAYOUT
def check_layout() -> None:
    print("\nLAYOUT")

    required_files = [
        "requirements.txt",
        "backend/ingest.py",
        "backend/retrievers.py",
        "backend/api.py",
        "frontend/index.html",
        "eval/goldset.jsonl",
        "eval/run_eval.py",
    ]
    for rel in required_files:
        (ok if (ROOT / rel).is_file() else fail)(rel)

    for rel in ["docker-compose.yml", "db/schema.sql", "backend/db.py"]:
        if not (ROOT / rel).is_file():
            warn(f"{rel} missing (only needed for the optional Postgres backend)")

    if not CORPUS.is_dir():
        fail("data/corpus/ missing", "mkdir -p data/corpus")
    else:
        n = len(list(CORPUS.glob("*.md")))
        ok(f"data/corpus/ exists with {n} markdown file(s)")

    if (ROOT / "web").is_dir():
        warn("web/ still present",
             "the interface is now frontend/index.html, served by the API; web/ can be deleted")

    if (CORPUS / "TEMPLATE.md").exists():
        fail("TEMPLATE.md is inside data/corpus/ and will be indexed as real content",
             "mv data/corpus/TEMPLATE.md data/TEMPLATE.md")

    if (ROOT / ".env").is_file():
        ok(".env exists")
    else:
        warn(".env not created yet", "cp .env.example .env")

    gi = ROOT / ".gitignore"
    if gi.is_file():
        body = gi.read_text()
        missing = [p for p in (".env", ".venv/", "node_modules/", "data/index/")
                   if p not in body]
        (ok if not missing else fail)(
            ".gitignore covers secrets and build dirs" if not missing
            else f".gitignore missing entries: {', '.join(missing)}")
    else:
        fail(".gitignore missing")

    for junk in ("healthdesk-rag-prototype.jsx", "healthdesk-rag-prototype_jsx.txt"):
        if (ROOT / junk).exists():
            warn(f"{junk} present", "retired; its logic is the keyword_overlap baseline now")


# ------------------------------------------------------------------ DEPS
def check_deps() -> None:
    print("\nDEPS")

    v = sys.version_info
    if v.major == 3 and v.minor in (11, 12):
        ok(f"Python {v.major}.{v.minor}.{v.micro}")
    elif v.major == 3 and v.minor >= 13:
        warn(f"Python {v.major}.{v.minor} is newer than recommended",
             "3.11 or 3.12 avoids ML wheel gaps")
    else:
        fail(f"Python {v.major}.{v.minor} too old", "install 3.12")

    import os

    in_container = (
        Path("/.dockerenv").exists()
        or os.environ.get("REMOTE_CONTAINERS") == "true"
        or os.environ.get("CODESPACES") == "true"
    )
    in_venv = sys.prefix != sys.base_prefix

    if in_container:
        ok("running inside a container (venv not required; the container is the boundary)")
    elif in_venv:
        ok(f"virtualenv active ({Path(sys.prefix).name})")
    else:
        fail("not running inside a virtualenv")
        print(f"        {DIM}fix: source .venv/bin/activate  "
              f"(Windows: .\\.venv\\Scripts\\Activate.ps1){RESET}")

    for mod, note in [
        ("numpy", "required"),
        ("sentence_transformers", "required for --dense"),
        ("fastapi", "required for the API"),
        ("psycopg", "required for Postgres"),
        ("pgvector", "required for vector type adaptation"),
        ("dotenv", "required to read .env"),
    ]:
        try:
            __import__(mod)
            ok(f"import {mod}")
        except ImportError:
            fail(f"import {mod} ({note})", "pip install -r requirements.txt")


# ---------------------------------------------------------------- CORPUS
FRONT_MATTER_KEYS = ["doc_id", "title", "source_name", "source_url", "license", "last_reviewed"]
PLACEHOLDERS = {
    "pending", "todo", "tbd", "", "xxx",
    "not_sourced", "unsourced", "unsourced_placeholder", "none", "n/a",
}


def parse_front_matter(raw: str) -> dict:
    if not raw.startswith("---"):
        return {}
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {}
    meta = {}
    for line in parts[1].strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def check_corpus() -> None:
    print("\nCORPUS")

    if not CORPUS.is_dir():
        fail("no corpus directory to check")
        return

    files = sorted(CORPUS.glob("*.md"))
    if not files:
        fail("data/corpus/ is empty", "cp data/TEMPLATE.md data/corpus/<topic>.md")
        return

    seen_ids: dict[str, str] = {}
    total_sections = 0
    unsourced = 0

    for path in files:
        raw = path.read_text(encoding="utf-8")
        label = path.name
        meta = parse_front_matter(raw)

        if not meta:
            fail(f"{label}: no YAML front matter", "must start with a --- block")
            continue

        missing = [k for k in FRONT_MATTER_KEYS if k not in meta]
        if missing:
            fail(f"{label}: front matter missing {', '.join(missing)}")

        doc_id = meta.get("doc_id", "")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", doc_id or ""):
            fail(f"{label}: doc_id '{doc_id}' is not kebab-case")
        elif doc_id in seen_ids:
            fail(f"{label}: doc_id '{doc_id}' already used by {seen_ids[doc_id]}")
        else:
            seen_ids[doc_id] = label

        url = meta.get("source_url", "").strip()
        if url.lower() in PLACEHOLDERS:
            unsourced += 1
        elif not url.startswith("http"):
            warn(f"{label}: source_url is not a URL ({url!r})")

        if meta.get("license", "").strip().lower() in PLACEHOLDERS:
            warn(f"{label}: license not stated", "needed for your ethics section")

        headers = re.findall(r"^##\s+(.+)$", raw, re.MULTILINE)
        if not headers:
            fail(f"{label}: no '## ' section headers", "the chunker splits on these")
            continue

        total_sections += len(headers)

        body_after = raw.split("---", 2)[-1]
        blocks = re.split(r"^##\s+.+$", body_after, flags=re.MULTILINE)[1:]
        for header, block in zip(headers, blocks):
            words = len(block.split())
            if words < 25:
                warn(f"{label} / '{header}': only {words} words",
                     "under ~40 words carries too little context to answer with")
            elif words > 240:
                warn(f"{label} / '{header}': {words} words will be split by the window",
                     "consider splitting it yourself so you control the boundary")

        if re.search(r"^###", raw, re.MULTILINE):
            warn(f"{label}: contains '###' headers, which the chunker ignores")

    ok(f"{len(files)} documents, {total_sections} sections, {len(seen_ids)} unique doc_ids")

    if unsourced:
        fail(f"{unsourced} document(s) have no real source_url",
             "every unsourced doc is a hole in your methodology section")

    if len(files) < 25:
        warn(f"only {len(files)} documents; target is 25 to 60",
             "retrieval is not a real problem below a few hundred chunks")

    try:
        sys.path.insert(0, str(ROOT / "backend"))
        from ingest import load_chunks

        chunks = load_chunks()
        counts = [len(c.text.split()) for c in chunks]
        ok(f"chunker produced {len(chunks)} chunks "
           f"(min {min(counts)} / mean {sum(counts)//len(counts)} / max {max(counts)} words)")
        if len(chunks) < 300:
            warn(f"{len(chunks)} chunks; target is 300 to 800")
        ids = [c.chunk_id for c in chunks]
        if len(ids) != len(set(ids)):
            fail("duplicate chunk_ids generated",
                 "two sections in one file share a header name")
    except Exception as exc:  # noqa: BLE001
        fail(f"chunker raised {type(exc).__name__}: {exc}")


# ------------------------------------------------------------------ MAIN
def main() -> int:
    print("HealthDesk setup verification")
    print(f"{DIM}root: {ROOT}{RESET}")

    check_layout()
    check_deps()
    check_corpus()

    print("\n" + "-" * 60)
    if fails:
        print(f"{RED}{len(fails)} failure(s){RESET}, {len(warns)} warning(s). "
              f"Fix the failures before moving on.")
        return 1
    print(f"{GREEN}No failures{RESET}, {len(warns)} warning(s). "
          f"{'Warnings are things a reviewer could ask about.' if warns else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
