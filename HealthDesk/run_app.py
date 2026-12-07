"""
One-command launcher: starts HealthDesk and opens it in the browser.

    .venv\\Scripts\\python.exe run_app.py        (Windows)
    .venv/bin/python run_app.py                 (macOS / Linux)

Uses port 8000, or the next free port if 8000 is busy, and opens the browser
only once the server is actually ready. Press Ctrl+C to stop.
"""

from __future__ import annotations

import os
import shutil
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)


def load_env() -> None:
    """Read .env so settings apply without extra command-line flags."""
    env, example = ROOT / ".env", ROOT / ".env.example"
    if not env.exists() and example.exists():
        shutil.copy(example, env)
        print("Created .env from .env.example")
    if env.exists():
        from dotenv import load_dotenv
        load_dotenv(env, override=False)


def free_port(start: int = 8000) -> int:
    for port in range(start, start + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise SystemExit("No free port between 8000 and 8019. Close other servers and try again.")


def open_when_ready(url: str) -> None:
    for _ in range(600):  # first start may download the model: allow up to ~5 min
        try:
            urllib.request.urlopen(url, timeout=1)
            break
        except urllib.error.HTTPError:
            break  # any HTTP answer means the server is up
        except Exception:
            time.sleep(0.5)
    else:
        return
    print(f"\n  HealthDesk is ready:  {url}\n  (Press Ctrl+C in this window to stop.)\n")
    webbrowser.open(url)


def prepare() -> None:
    """Download the embedding model and build the search index now, so the
    first real start (e.g. during a presentation) is fast and works offline."""
    sys.path.insert(0, str(ROOT / "backend"))
    from ingest import load_chunks
    from retrievers import DenseRetriever

    chunks = load_chunks()
    DenseRetriever(chunks)
    print(f"Search index ready: {len(chunks)} passages from {len({c.doc_id for c in chunks})} documents.")


def main() -> None:
    try:
        import uvicorn  # noqa: F401
    except ImportError:
        raise SystemExit("Dependencies are missing. Run the setup script first (setup_windows.bat or setup_mac.sh).")

    load_env()
    if "--prepare" in sys.argv:
        prepare()
        return
    port = free_port()
    url = f"http://localhost:{port}"
    print(f"Starting HealthDesk on {url} ...")
    print("The first start can take a minute while the search index loads.")
    threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()

    import uvicorn
    uvicorn.run("api:app", app_dir=str(ROOT / "backend"), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
