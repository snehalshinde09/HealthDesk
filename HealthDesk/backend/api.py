"""
FastAPI retrieval service.

Deliberately retrieval-only right now. There is no LLM call in this file yet.

Reason: a generator sitting on top of 30 placeholder chunks produces plausible
text that tells you nothing about whether your system works, and it hides
retrieval bugs behind fluent prose. Get /search returning the right chunks on a
real corpus first; /chat comes after, with the guardrails.

Run:  uvicorn api:app --reload --port 8000   (from inside backend/)
Docs: http://localhost:8000/docs
"""

from __future__ import annotations

import os
import sys
import time
import sqlite3
import hmac
import hashlib
import secrets
import base64
import json
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI, HTTPException, Request # noqa: E402
from fastapi.responses import HTMLResponse          # noqa: E402
from pydantic import BaseModel, Field               # noqa: E402

from ingest import load_chunks                       # noqa: E402
from retrievers import HybridRetriever, BM25Retriever, DenseRetriever  # noqa: E402

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

TOP_K = int(os.getenv("TOP_K", "3"))
THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.35"))
USE_DB = os.getenv("RETRIEVAL_BACKEND", "memory") == "postgres"

# Which retriever serves live traffic. Default changed from hybrid to dense after
# the 19 Aug eval run, for two reasons:
#
# 1. Dense beat hybrid on this corpus (R@3 1.000 vs 0.925, MRR 0.963 vs 0.823).
#    RRF weights both retrievers equally, and BM25 is much weaker here, so
#    fusing dragged the strong retriever down.
#
# 2. More seriously, RRF scores sit near 1/60, so a 0.35 threshold could never be
#    met and `grounded` was always False. A threshold only means something on the
#    scale it was calibrated on. Cosine similarity is 0 to 1; RRF is not.
#
# Revisit once the corpus is large enough for BM25 to compete on rare terms.
RETRIEVER = os.getenv("RETRIEVER", "dense").lower()

app = FastAPI(title="HealthDesk", version="0.2.0")

# Authentication lives in a small local SQLite file, independent of the
# optional retrieval database. Passwords use PBKDF2; API tokens are signed.
AUTH_DB = Path(os.getenv("AUTH_DB_PATH", str(Path(__file__).resolve().parent.parent / "data" / "users.sqlite3")))
AUTH_SECRET = os.getenv("AUTH_SECRET", "")
TOKEN_TTL_HOURS = int(os.getenv("AUTH_TOKEN_TTL_HOURS", "12"))


def _auth_secret() -> bytes:
    global AUTH_SECRET
    if not AUTH_SECRET:
        secret_file = AUTH_DB.with_suffix(".key")
        secret_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            AUTH_SECRET = secret_file.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            AUTH_SECRET = secrets.token_urlsafe(48)
            secret_file.write_text(AUTH_SECRET, encoding="utf-8")
        try:
            secret_file.chmod(0o600)
        except OSError:
            pass
    return AUTH_SECRET.encode("utf-8")


def _auth_connect():
    AUTH_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(AUTH_DB)
    conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL, password_hash TEXT NOT NULL, salt TEXT NOT NULL, created_at TEXT NOT NULL)")
    return conn


@contextmanager
def _auth_db():
    conn = _auth_connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _token(email: str) -> str:
    payload = json.dumps({"sub": email, "exp": int((datetime.now(timezone.utc) + timedelta(hours=TOKEN_TTL_HOURS)).timestamp())}, separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    sig = hmac.new(_auth_secret(), body.encode(), hashlib.sha256).digest()
    return body + "." + base64.urlsafe_b64encode(sig).decode().rstrip("=")


def _authenticated_email(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "Sign in to continue")
    try:
        body, signature = auth[7:].split(".", 1)
        expected = base64.urlsafe_b64encode(hmac.new(_auth_secret(), body.encode(), hashlib.sha256).digest()).decode().rstrip("=")
        if not hmac.compare_digest(signature, expected):
            raise ValueError("signature")
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if int(payload["exp"]) < int(datetime.now(timezone.utc).timestamp()):
            raise ValueError("expired")
        with _auth_db() as conn:
            exists = conn.execute("SELECT 1 FROM users WHERE email=?", (payload["sub"],)).fetchone()
        if not exists:
            raise ValueError("user")
        return payload["sub"]
    except Exception:
        raise HTTPException(401, "Session expired or invalid. Please sign in again.")


@app.middleware("http")
async def require_authentication(request: Request, call_next):
    # The app shell and credential exchange must be reachable before login.
    if request.url.path not in {"/", "/auth/register", "/auth/login"}:
        try:
            request.state.user_email = _authenticated_email(request)
        except HTTPException as exc:
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    return await call_next(request)


class AuthRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=80)


@app.post("/auth/register")
def register(req: AuthRequest) -> dict:
    email = req.email.strip().lower()
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise HTTPException(400, "Enter a valid email address")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", req.password.encode(), salt, 310000)
    try:
        with _auth_db() as conn:
            conn.execute("INSERT INTO users(email,display_name,password_hash,salt,created_at) VALUES(?,?,?,?,?)", (email, req.display_name.strip()[:80] or email.split("@")[0], digest.hex(), salt.hex(), datetime.now(timezone.utc).isoformat()))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "An account with this email already exists")
    return {"token": _token(email), "email": email, "display_name": req.display_name.strip() or email.split("@")[0]}


@app.post("/auth/login")
def login(req: AuthRequest) -> dict:
    email = req.email.strip().lower()
    with _auth_db() as conn:
        row = conn.execute("SELECT display_name,password_hash,salt FROM users WHERE email=?", (email,)).fetchone()
    if not row:
        # Keep the response path expensive for unknown accounts too.
        hashlib.pbkdf2_hmac("sha256", req.password.encode(), b"healthdesk-fixed-salt", 310000)
        raise HTTPException(401, "Email or password is incorrect")
    digest = hashlib.pbkdf2_hmac("sha256", req.password.encode(), bytes.fromhex(row[2]), 310000).hex()
    if not hmac.compare_digest(digest, row[1]):
        raise HTTPException(401, "Email or password is incorrect")
    return {"token": _token(email), "email": email, "display_name": row[0]}


@app.get("/auth/me")
def me(request: Request) -> dict:
    email = request.state.user_email
    with _auth_db() as conn:
        row = conn.execute("SELECT email,display_name FROM users WHERE email=?", (email,)).fetchone()
    return {"email": row[0], "display_name": row[1]}

# No CORS middleware. The interface is served by this same app on this same port,
# so every request is same-origin. Add CORSMiddleware back only if you later host
# the interface somewhere else.

STATE: dict = {}


@app.on_event("startup")
def load_index() -> None:
    """Loads the model and index once at boot. Doing this per request would add
    seconds of model-load latency to every call."""
    if USE_DB:
        from db import PgVectorRetriever

        pg = PgVectorRetriever()
        STATE["retriever"] = pg
        STATE["backend"] = "postgres"
        STATE["chunk_count"] = None
    else:
        chunks = load_chunks()
        dense = DenseRetriever(chunks)
        if RETRIEVER == "bm25":
            STATE["retriever"] = BM25Retriever(chunks)
        elif RETRIEVER == "hybrid":
            STATE["retriever"] = HybridRetriever(chunks, [BM25Retriever(chunks), dense])
        else:
            STATE["retriever"] = dense
        STATE["backend"] = "memory"
        STATE["chunk_count"] = len(chunks)
        STATE["doc_count"] = len({c.doc_id for c in chunks})
        STATE["unsourced"] = sum(
            1 for c in chunks if not c.source_url.lower().startswith("http")
        )
    STATE["retriever_name"] = STATE["retriever"].name
    print(f"[startup] backend={STATE['backend']} retriever={STATE['retriever_name']}")


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    k: int = Field(default=TOP_K, ge=1, le=10)


class SourceOut(BaseModel):
    chunk_id: str
    doc_title: str
    section: str
    text: str
    source_url: str
    score: float


class SearchResponse(BaseModel):
    query: str
    grounded: bool
    threshold: float
    sources: list[SourceOut]
    latency_ms: int
    backend: str


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "backend": STATE.get("backend"),
        "retriever": STATE.get("retriever_name"),
        "chunks": STATE.get("chunk_count"),
        "documents": STATE.get("doc_count"),
        "unsourced_chunks": STATE.get("unsourced"),
        "threshold": THRESHOLD,
    }


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    """Serves the interface from frontend/index.html.

    The API and the interface are one server on one port. There is no separate
    frontend process, no npm, and no build step: `uvicorn api:app` plus a browser
    is the entire running system."""
    page = FRONTEND_DIR / "index.html"
    if not page.exists():
        raise HTTPException(500, f"Interface file missing at {page}")
    return page.read_text(encoding="utf-8")


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    retriever = STATE.get("retriever")
    if retriever is None:
        raise HTTPException(503, "Index not loaded")

    t0 = time.perf_counter()
    hits = retriever.search(req.query, k=req.k)
    latency = int((time.perf_counter() - t0) * 1000)

    # `grounded` is reported, not enforced. The endpoint returns the chunks
    # either way so you can see what a below-threshold match actually looked
    # like. Enforcement belongs in /chat, where a wrong answer does damage.
    top = hits[0].score if hits else 0.0

    return SearchResponse(
        query=req.query,
        grounded=bool(hits) and top >= THRESHOLD,
        threshold=THRESHOLD,
        sources=[
            SourceOut(
                chunk_id=h.chunk.chunk_id,
                doc_title=h.chunk.doc_title,
                section=h.chunk.section,
                text=h.chunk.text,
                source_url=h.chunk.source_url,
                score=round(h.score, 4),
            )
            for h in hits
        ],
        latency_ms=latency,
        backend=STATE["backend"],
    )


# ==============================================================================
# PERSONAL DIAGNOSTICS CENTER EXTENSION
# ==============================================================================

class SymptomCheckRequest(BaseModel):
    symptoms: List[str] = []
    free_text_issue: Optional[str] = None
    medical_history: Optional[str] = Field(default=None, max_length=2000)


class LabReportEntry(BaseModel):
    test_name: str
    value: float
    unit: Optional[str] = ""
    medical_history: Optional[str] = Field(default=None, max_length=2000)


# Reference ranges for laboratory tests
LAB_RANGES = {
    "platelet_count": {"min": 150000, "max": 450000, "unit": "/mcL", "label": "Platelet Count"},
    "wbc": {"min": 4500, "max": 11000, "unit": "/mcL", "label": "White Blood Cell Count"},
    "fasting_glucose": {"min": 70, "max": 99, "unit": "mg/dL", "label": "Fasting Blood Glucose"},
    "hemoglobin": {"min": 12.0, "max": 17.5, "unit": "g/dL", "label": "Hemoglobin"}
}


@app.post("/diagnostics/check-symptoms")
def check_symptoms(req: SymptomCheckRequest):
    retriever = STATE.get("retriever")
    if retriever is None:
        raise HTTPException(503, "Index not loaded")

    query_parts = []
    if req.symptoms:
        query_parts.append("Symptoms: " + ", ".join(req.symptoms))
    if req.free_text_issue:
        query_parts.append(req.free_text_issue)
    if req.medical_history and req.medical_history.strip():
        query_parts.append("Relevant medical history: " + req.medical_history.strip())

    combined_query = " ".join(query_parts)
    if not combined_query.strip():
        raise HTTPException(status_code=400, detail="Select at least one symptom or describe your issue.")

    hits = retriever.search(combined_query, k=3)
    
    return {
        "matched_symptoms": req.symptoms,
        "query": combined_query,
        "results": [
            {
                "title": h.chunk.doc_title,
                "section": h.chunk.section,
                "text": h.chunk.text,
                "score": round(h.score, 4)
            }
            for h in hits
        ]
    }


@app.post("/diagnostics/read-report")
def read_report(entry: LabReportEntry):
    retriever = STATE.get("retriever")
    if retriever is None:
        raise HTTPException(503, "Index not loaded")

    key = entry.test_name.lower().replace(" ", "_")
    ref = LAB_RANGES.get(key)

    if not ref:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported test '{entry.test_name}'. Supported tests: {list(LAB_RANGES.keys())}"
        )

    status = "normal"
    if entry.value < ref["min"]:
        status = "low"
    elif entry.value > ref["max"]:
        status = "high"

    query_text = f"causes of {status} {ref['label']}"
    if entry.medical_history and entry.medical_history.strip():
        query_text += " Relevant medical history: " + entry.medical_history.strip()
    hits = retriever.search(query_text, k=2)

    return {
        "test_name": ref["label"],
        "value": entry.value,
        "unit": ref["unit"],
        "reference_range": f"{ref['min']} - {ref['max']} {ref['unit']}",
        "status": status,
        "medical_context": [
            {
                "title": h.chunk.doc_title,
                "section": h.chunk.section,
                "text": h.chunk.text,
                "score": round(h.score, 4)
            }
            for h in hits
        ]
    }
