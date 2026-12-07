# HealthDesk

> ## ▶ Just want to run it? (presenters start here)
>
> **You only need Python 3.10+** from https://www.python.org/downloads/. On Windows, tick
> *"Add python.exe to PATH"* during install.
>
> | | Windows | macOS / Linux |
> |---|---|---|
> | **1. Setup** (once, needs internet, 5 to 10 min) | Double-click `setup_windows.bat` | `bash setup_mac.sh` |
> | **2. Run** (works offline after setup) | Double-click `start_windows.bat` | `bash start_mac.sh` |
>
> The browser opens by itself. Click **Create an account** (any email, password of 8+
> characters), and you're in. Keep the black window open while presenting, and close it
> to stop.
>
> Full explanation of the project, a demo script and troubleshooting:
> **[PROJECT_GUIDE.md](PROJECT_GUIDE.md)**

---

One folder. One virtual environment. One command to run everything.

There is no separate frontend server, no Node, and no build step. The interface
is a single HTML file that the Python API serves itself, so the whole running
system is `uvicorn` plus a browser tab.

---

## The folder

```
healthdesk/
├─ backend/          the API and the retrieval code
│   ├─ api.py        web server: serves the interface AND /search
│   ├─ ingest.py     splits corpus documents into retrievable passages
│   ├─ retrievers.py the four search methods being compared
│   └─ db.py         optional Postgres backend
├─ frontend/
│   └─ index.html    the interface, plain HTML, no build step
├─ data/
│   ├─ corpus/       your health documents, one file per topic
│   └─ TEMPLATE.md   copy this to add a new document
├─ eval/
│   ├─ goldset.jsonl the labelled questions used for scoring
│   └─ run_eval.py   produces the numbers for your paper
├─ db/schema.sql     optional, only if you use Postgres
├─ docs/             plan, deck reconciliation, design notes
├─ .venv/            the one Python environment
├─ .vscode/          run configurations and tasks
├─ verify_setup.py   checks the project and lints the corpus
└─ requirements.txt
```

Everything runs from this folder with the same `.venv`. Nothing lives elsewhere.

---

## Running it

Open the folder in VS Code, press **F5**, pick **"Run HealthDesk"**. The browser
opens on http://localhost:8000 by itself. That is the whole thing.

The same F5 menu holds everything else:

| Name | What it does |
|---|---|
| Run HealthDesk | Starts the app and opens the browser |
| Score the retrievers | Full comparison, writes `results.csv` |
| Score the retrievers (fast) | Same, without the model download |
| Check the corpus | Verifies setup and lints every document |
| Seed Postgres (optional) | Only if you are using the database |

`Ctrl+Shift+P` then **Tasks: Run Task** adds **REGRESSION**, which clears the
embedding cache, checks the corpus, and re-scores in one sequence. Run it before
any supervisor meeting so the numbers you quote match the code.

Terminal equivalent:

```powershell
cd backend
..\.venv\Scripts\Activate.ps1
python -m uvicorn api:app --reload --port 8000
```

---

## First-time setup

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
python verify_setup.py
```

Then `Ctrl+Shift+P`, "Python: Select Interpreter", choose the `.venv` entry. If a
"Restricted Mode" banner appears at the top of VS Code, click Manage then Trust,
or the Python extension never activates.

---

## Adding a health document

```powershell
copy data\TEMPLATE.md data\corpus\hypertension.md
```

Fill in the front matter with a real source URL and licence, write the sections
under `## ` headings, then press F5 and choose **Check the corpus**. It lints
that file and names what to fix.

After any corpus change, run the **REGRESSION** task. It clears the cached
embeddings, which is the step everyone forgets, and stale embeddings mean your
numbers describe yesterday's corpus.

---

## Settings

`.env` controls behaviour without touching code:

| Setting | Default | Effect |
|---|---|---|
| `RETRIEVER` | `dense` | `dense`, `bm25`, or `hybrid` |
| `SIMILARITY_THRESHOLD` | `0.35` | Below this, the system declines to answer |
| `TOP_K` | `3` | How many passages to retrieve |
| `RETRIEVAL_BACKEND` | `memory` | `memory` needs no database; `postgres` does |

## Accounts and API access

HealthDesk requires an account before using the search and diagnostics API.
Create an account in the browser, then sign in. Passwords are stored as salted
PBKDF2 hashes in `data/users.sqlite3`; sessions use signed bearer tokens that
expire after 12 hours by default. The user database is separate from the
optional retrieval database. Set a long random `AUTH_SECRET` in `.env` before
deploying; local runs create and ignore `data/users.key` automatically. Changing
the signing secret invalidates existing sessions. Keep `/auth/register` reachable
only where you intend to allow new account creation.

Thresholds belong to a retriever, not to the system. Cosine scores run 0 to 1, so
0.35 is meaningful for `dense`. Fusion scores sit near 1/60, so the same number
would reject everything. Recalibrate if you switch.

---

## Optional: Postgres

Not required. `memory` mode loads the corpus at startup and needs no database.
Postgres exists because the deck promises a vector store and because product
features would eventually need persistence.

```powershell
docker compose up -d
python backend\db.py --seed
python backend\db.py --parity
```

Then set `RETRIEVAL_BACKEND=postgres` in `.env` and restart. `--parity` confirms
the database returns exactly what the in-memory path returns.

---

## Current state

**Working:** chunking, four retrievers, the evaluation harness, the API, the
interface, and the refusal threshold.

**Not built:** the emergency symptom check, follow-up question rewriting, and
written answers from a language model. All three sit on top of retrieval, which
is why retrieval came first.

**The corpus is placeholder text with no verified sources.** `verify_setup.py`
reports that as a failure on every run and will keep doing so until real sourced
documents replace it. Until then every number the system produces demonstrates
the mechanism rather than measuring anything publishable.

Read `START_HERE.md` for what to do next, and `docs/PLAN.md` for the schedule.
