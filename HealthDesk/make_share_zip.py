"""
Builds dist/HealthDesk.zip: a clean copy of the project to send to someone else.

    .venv\\Scripts\\python.exe make_share_zip.py

Left out on purpose:
  - private data: user accounts (data/users.sqlite3), the signing key, .env
  - machine-specific folders: .venv (never works on another computer), caches
  - git history and unrelated personal folders (output/, tmp/)
The receiver runs setup_windows.bat (or setup_mac.sh) once to rebuild what is missing.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist" / "HealthDesk.zip"
TOP = "HealthDesk"

SKIP_DIRS = {".git", ".claude", "__pycache__", "output", "tmp", "dist", ".pytest_cache", "node_modules"}
SKIP_PATHS = {"data/index", "data/users.sqlite3", "data/users.key", ".env"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".sqlite3", ".log"}


def skipped(rel: Path) -> bool:
    parts = rel.parts
    if any(p in SKIP_DIRS or p.startswith(".venv") for p in parts):
        return True
    posix = rel.as_posix()
    if any(posix == s or posix.startswith(s + "/") for s in SKIP_PATHS):
        return True
    return rel.suffix in SKIP_SUFFIXES


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    files = sorted(p for p in ROOT.rglob("*") if p.is_file() and not skipped(p.relative_to(ROOT)))
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            rel = p.relative_to(ROOT)
            info = zipfile.ZipInfo.from_file(p, f"{TOP}/{rel.as_posix()}")
            if p.suffix == ".sh":
                info.external_attr = 0o100755 << 16  # executable on macOS / Linux
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, p.read_bytes())
    size_kb = OUT.stat().st_size // 1024
    print(f"Created {OUT}  ({len(files)} files, {size_kb} KB)")
    print("Excluded: accounts database, signing key, .env, .venv, caches, git history, output/, tmp/")


if __name__ == "__main__":
    main()
