# HealthDesk: Project Guide

**A source-grounded health information assistant built on Retrieval-Augmented Generation (RAG) retrieval.**

University final-year project. This guide covers what the project is, how it works,
how to install and run it on a new Windows machine, and where all its data lives.

**New to the project? Read it in this order:**

1. Section 1 for what HealthDesk does (2 minutes)
2. Section 3 to get it running (about 10 minutes, mostly waiting for installs)
3. Section 4 for where accounts, documents and settings are stored, and how to look at them
4. Section 2 for how the pieces fit together, once you've seen it working

**Presenting it?** Go straight to the [Quick start](#quick-start-two-double-clicks) and
the [Presentation guide](#12-presentation-guide-and-demo-script).

---

## Quick start (two double-clicks)

You only need **Python 3.10 or newer** from https://www.python.org/downloads/. On Windows,
tick **"Add python.exe to PATH"** on the first installer screen.

| Step | Windows | macOS / Linux (Terminal, in this folder) |
|---|---|---|
| **1. Setup**: once, needs internet, 5 to 10 min | Double-click **`setup_windows.bat`** | `bash setup_mac.sh` |
| **2. Run**: every time, works offline | Double-click **`start_windows.bat`** | `bash start_mac.sh` |

Setup installs the packages, downloads the AI model and builds the search index, so on the
day the app starts in seconds **without internet**. When you run it, the browser opens
automatically at http://localhost:8000. If port 8000 is busy, the next free port is used
and opened instead. **Keep the black terminal window open** while using the app, and close
it (or press `Ctrl + C`) to stop.

On first use, click **Create an account**. Any email and any password of 8+ characters
works, and the account is stored only on that computer. Section 3 explains the same steps
manually if you prefer the command line.

---

## 1. What this project is about

People often search the web for health questions and get answers with no clear source,
or confident answers to questions nobody has reviewed. HealthDesk takes a different
approach:

1. It answers **only from a fixed set of reviewed health documents** (the *corpus*).
2. Every result shows **which document and section it came from** and **how closely it
   matched** the question (a similarity score from 0 to 1).
3. If nothing in the documents matches well enough, it **declines to answer** instead of
   guessing. This is called *grounding* with a *refusal threshold*.

The research part of the project compares **four retrieval methods** (keyword overlap,
BM25, dense embeddings, and a hybrid of BM25 + dense) on a labelled question set. It
measures which method finds the right passage most reliably, and which one best separates
answerable questions from out-of-scope ones.

> HealthDesk provides general health information only. It does not diagnose, does not
> prescribe, and is not an emergency service.

### Features

| Feature | What the user does | What the system does |
|---|---|---|
| **Ask a question** | Types a health question | Retrieves the top 3 matching passages, shows a match-strength meter against the threshold, and says whether the question is covered |
| **Symptom review** | Selects symptoms and optionally describes them | Builds a combined query and returns the most relevant passages (reading material, not a diagnosis) |
| **Lab report reader** | Chooses a test (platelets, WBC, fasting glucose, hemoglobin) and enters a value | Classifies the value as low, normal or high against adult reference ranges, plots it on a range bar, and retrieves related information |
| **Health profile** | Writes conditions, allergies and medications | Kept in the browser tab only and added to symptom and lab queries to make results more relevant. Never stored on the server |
| **About the system** | Opens the page | Shows live system status (documents, passages, retriever, threshold) and explains how retrieval works |
| **Accounts** | Creates an account, signs in | Salted PBKDF2 password hashes in a local SQLite file, plus signed session tokens that expire after 12 hours |

---

## 2. How it works

### Architecture

```mermaid
flowchart LR
    U[Browser<br/>frontend/index.html] -- "HTTP (same origin)" --> API[FastAPI server<br/>backend/api.py]
    API --> AUTH[(users.sqlite3<br/>accounts)]
    API --> R{Retriever<br/>dense / bm25 / hybrid}
    R --> IDX[In-memory index<br/>MiniLM embeddings]
    IDX --- C[data/corpus/*.md<br/>health documents]
    R -. optional .-> PG[(Postgres + pgvector)]
```

There is **one server and one port**. The FastAPI app serves both the API and the web
page, so there is no Node.js, no separate frontend server, and no build step.

### Request flow for a question

```
 1. EMBED     "How is BMI calculated?"  ->  384-number vector (all-MiniLM-L6-v2, runs locally)
 2. RETRIEVE  cosine similarity against every passage vector  ->  top 3 passages
 3. CHECK     best score >= SIMILARITY_THRESHOLD (0.35)?  ->  grounded = true / false
 4. SHOW      passages + source + score + verdict are returned to the browser
```

### Main components

| File | Role |
|---|---|
| `backend/ingest.py` | Reads each Markdown document in `data/corpus/`, parses its front matter (title, source URL, licence), and splits it into passages by `## ` section heading |
| `backend/retrievers.py` | The four retrieval methods: `KeywordOverlapRetriever` (baseline), `BM25Retriever`, `DenseRetriever` (sentence-transformers), `HybridRetriever` (Reciprocal Rank Fusion) |
| `backend/api.py` | FastAPI web server: authentication, `/search`, symptom review, lab reader, and serving the interface |
| `backend/db.py` | Optional Postgres + pgvector backend and seeder |
| `frontend/index.html` | The whole user interface: plain HTML, CSS and JavaScript, with no external libraries or web fonts, so it works offline |
| `eval/run_eval.py` | Evaluation harness that produces the results table |
| `eval/goldset.jsonl` | 48 labelled questions: in-corpus, paraphrase, emergency, and out-of-scope |
| `verify_setup.py` | Checks the environment and lints every corpus document |
| `inspect_data.py` | Read-only viewer for accounts, documents and the embedding cache (section 4) |

### Technology stack

| Layer | Technology |
|---|---|
| Language | Python 3 (tested on 3.13) |
| Web framework | FastAPI + Uvicorn |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` (local, no API key) |
| Sparse retrieval | BM25 (own implementation) |
| Auth storage | SQLite (built into Python) |
| Optional vector DB | PostgreSQL 16 + pgvector via Docker |
| Frontend | HTML, CSS, vanilla JavaScript |

### API endpoints

All endpoints except `/`, `/auth/register` and `/auth/login` need an
`Authorization: Bearer <token>` header.

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Serves the web interface |
| POST | `/auth/register` | Create an account `{email, password, display_name}` |
| POST | `/auth/login` | Sign in `{email, password}` and receive a token |
| GET | `/auth/me` | Current user |
| GET | `/health` | System status: documents, chunks, retriever, threshold |
| POST | `/search` | `{query, k}` returns passages, scores and `grounded` |
| POST | `/diagnostics/check-symptoms` | `{symptoms[], free_text_issue, medical_history}` |
| POST | `/diagnostics/read-report` | `{test_name, value, medical_history}` returns status, reference range and context |

Interactive API docs are at http://localhost:8000/docs. They are behind sign-in like the rest of the API.

---

## 3. How to run it

### Requirements

- Windows 10/11 (macOS and Linux also work, with the commands adjusted)
- **Python 3.10 or newer**, installed from python.org (tested on 3.13)
- About 2 GB of free disk space (PyTorch is pulled in by sentence-transformers)
- An internet connection the **first time only**, to install packages and download the embedding model (about 90 MB)

### First-time setup

Open PowerShell in the project folder (`healthdesk-cdf`) and run these commands one at a time.

1. Create a virtual environment:

```powershell
py -m venv .venv
```

2. Install the dependencies. This takes a few minutes:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. Create your settings file:

```powershell
copy .env.example .env
```

4. Optionally, check the setup and lint the corpus:

```powershell
.\.venv\Scripts\python.exe verify_setup.py
```

> **Copied this folder from another computer?** A `.venv` folder does not move between
> machines, because it stores the absolute path of the Python that created it. If you see
> `did not find executable at 'C:\Users\<someone-else>\...'`, delete or rename `.venv` and
> repeat steps 1 and 2.

### Start the app

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --app-dir backend --env-file .env --port 8000
```

`--env-file .env` makes the server read your settings. Without it, the built-in defaults
are used. Wait for `Application startup complete`. The first start takes longer while the embedding
model downloads. Then open **http://localhost:8000** in your browser.

To stop the server, press `Ctrl + C` in the terminal.

**Shortcut:** this command does the same thing, reads `.env` automatically, picks a free
port and opens the browser when the app is ready. It is what `start_windows.bat` runs:

```powershell
.\.venv\Scripts\python.exe run_app.py
```

**In VS Code:** open the folder, press **F5** and choose **Run HealthDesk**.

### Using the app

1. **Create an account.** Click **Create an account**, then enter your name, any email
   address, and a password of at least 8 characters. Accounts are stored only on your
   computer in `data/users.sqlite3`. There is no default login.
2. **Ask a question.** Type a question or click an example, such as *How is BMI calculated?*
   A green banner means the documents cover it. Try *What is the capital of Australia?* to
   see the system decline an out-of-scope question.
3. **Symptom review.** Click symptom chips, such as *High fever* and *Rash*, then
   **Find relevant information**.
4. **Lab report reader.** Pick *Platelet count*, enter `95000`, and click **Analyze**. The
   value is flagged *Below normal range* and shown on the range bar.
5. **Health profile.** Add conditions or medications. They are included in symptom and lab
   lookups and cleared when you sign out.
6. **About the system.** Shows live status and explains the retrieval pipeline. This page
   is useful during a demo or viva.

The moon icon in the sidebar switches between light and dark themes.

---

## 4. Where everything is stored (and how to look at it)

HealthDesk has **no cloud services and no hidden database**. Everything lives as ordinary
files inside the project folder, apart from two caches noted below.

### 4.1 Map of all stored data

| What | Where | Format | Created when | In git? |
|---|---|---|---|---|
| **User accounts** | `data/users.sqlite3` | SQLite database file | First account is registered | No (private) |
| **Session signing key** | `data/users.key` | One line of random text | First sign-in | No (secret) |
| **Health documents (corpus)** | `data/corpus/*.md` | Markdown with a header block | Written by hand | Yes |
| **Template for new documents** | `data/TEMPLATE.md` | Markdown | Already provided | Yes |
| **Embedding cache** | `data/index/*.pkl` | Python pickle (numbers) | First server start or evaluation | No (rebuilt automatically) |
| **Evaluation questions** | `eval/goldset.jsonl` | One JSON object per line | Written by hand | Yes |
| **Settings** | `.env` (copied from `.env.example`) | `KEY=value` lines | Setup step 3 | No (may hold secrets) |
| **Lab reference ranges** | `backend/api.py` → `LAB_RANGES` | Python dictionary | In the code | Yes |
| **Downloaded AI model** | `C:\Users\<you>\.cache\huggingface\hub\` | Model files (~90 MB) | First server start | No (outside the project) |
| **Sign-in token, health profile, theme** | The web browser, not the server | Browser storage | While using the app | No |
| **Optional Postgres data** | Docker volume `pgdata` | PostgreSQL | `docker compose up -d` | No |

**The quickest way to see all of it:** a read-only helper script prints accounts,
documents and cache files.

```powershell
.\.venv\Scripts\python.exe inspect_data.py
```

| Command | Shows |
|---|---|
| `inspect_data.py` | Overview: accounts, documents and cache |
| `inspect_data.py users` | Registered accounts (passwords hidden) |
| `inspect_data.py corpus` | Each document, its title and its source URL |
| `inspect_data.py chunks` | Every passage the search engine uses, with its ID |
| `inspect_data.py chunks malaria` | Passages from one document only |
| `inspect_data.py index` | Embedding cache files and their size |

### 4.2 User accounts: `data/users.sqlite3`

The accounts database is a single **SQLite** file. SQLite is a database that lives in one
file and needs no server. The app creates it automatically. It has one table:

**Table `users`**

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER | Auto-numbered row ID |
| `email` | TEXT, unique | Login email, stored in lowercase |
| `display_name` | TEXT | Name shown in the sidebar |
| `password_hash` | TEXT | PBKDF2-SHA256 hash of the password (310,000 rounds), in hex |
| `salt` | TEXT | 16 random bytes in hex, unique per user |
| `created_at` | TEXT | ISO date and time in UTC |

**Passwords are never stored.** Only a salted hash is kept, and a hash cannot be turned
back into the password. So nobody, including you, can look up a user's password. If a
password is forgotten, delete that account (see below) and register again.

**`data/users.key`** holds the secret used to sign sign-in tokens. If you delete it, a new
one is generated and everyone has to sign in again. Never share it.

#### Three ways to open the database

**Option A: the helper script** (easiest, read-only)

```powershell
.\.venv\Scripts\python.exe inspect_data.py users
```

**Option B: a graphical viewer** (best for browsing)

- **DB Browser for SQLite**, free from sqlitebrowser.org. Choose *Open Database Read Only*,
  pick `data\users.sqlite3`, then use the *Browse Data* tab.
- Or in **VS Code**, install the *SQLite Viewer* extension and click the `.sqlite3` file.

**Option C: run SQL yourself from Python** (no extra install needed)

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('data/users.sqlite3'); [print(r) for r in c.execute('SELECT id, email, display_name, created_at FROM users')]"
```

Useful queries to put inside the quotes:

```sql
SELECT COUNT(*) FROM users;                                    -- how many accounts
SELECT email, created_at FROM users ORDER BY created_at DESC;  -- newest first
SELECT * FROM users WHERE email = 'someone@example.com';       -- one account
```

**Deleting an account** (for example, a forgotten password). This permanently changes the
database. The example below opens a Python prompt:

```powershell
.\.venv\Scripts\python.exe
```

Then type these lines one at a time, replacing the email, and finish with `exit()`:

```python
import sqlite3
c = sqlite3.connect("data/users.sqlite3")
c.execute("DELETE FROM users WHERE email = ?", ("someone@example.com",))
c.commit()
```

To **start completely fresh**, stop the server and delete `data/users.sqlite3`. A new
empty database is created on the next registration.

### 4.3 Health documents: `data/corpus/`

Every `.md` file in this folder is one document. This is **the only knowledge the system
has**: it can only answer from what is written here. Each file has a header block (the
*front matter*) followed by sections:

```markdown
---
doc_id: malaria-guide
title: Malaria Diagnostic Overview
source_name: Centers for Disease Control and Prevention
source_url: https://www.cdc.gov/malaria/about/index.html
license: Public Domain
last_reviewed: 2026-08-01
---

## Symptoms
High fever accompanied by severe chills ...

## Diagnosis
Diagnosed using microscopic examination ...
```

**How a file becomes searchable passages** (`backend/ingest.py`):

1. The header is read for the title and source.
2. The body is split at every `## ` heading, so each section becomes a passage.
3. Sections longer than 220 words are cut into overlapping windows of 220 words, with 40
   words of overlap, so no passage is too long.
4. Each passage gets an ID in the form `doc_id::section-name::number`, for example
   `malaria-guide::symptoms::0`. The evaluation questions in `eval/goldset.jsonl` refer to
   these IDs as the correct answers.
5. The text that is embedded is `Title | Section` followed by the passage, which gives the
   model context.

You can open and edit these files in any text editor, such as Notepad or VS Code. To see
exactly what passages the search engine built from them:

```powershell
.\.venv\Scripts\python.exe inspect_data.py chunks
```

A source of `PENDING` or `NOT_SOURCED` means the document still needs a real, citable
reference. The app shows a "Demo content" banner until every passage has one.

### 4.4 Embedding cache: `data/index/`

Turning passages into vectors (lists of 384 numbers) takes a few seconds, so the results
are saved in files like `dense_sentence_transformers_all_MiniLM_L6_v2_55.pkl`. The number
at the end is the passage count. Each file holds the passage IDs and a 55 × 384 matrix of
numbers.

> **Important:** the cache is matched by passage IDs. If you **edit the text inside an
> existing section** without renaming it, the IDs don't change and the old vectors are
> reused. **After editing a document, delete the `data/index` folder** and restart. It is
> rebuilt automatically, so deleting it is always safe.

### 4.5 What the browser stores

Some data never reaches the server and lives only in your browser. To see it, press
**F12** → **Application** tab (Chrome or Edge) → **Storage**.

| Key | Storage type | Contents | Removed when |
|---|---|---|---|
| `healthdesk_token` | Session storage | Sign-in token | You sign out or close the tab |
| `healthdesk_history_<email>` | Session storage | Text from the Health profile page | You sign out or close the tab |
| `healthdesk_theme` | Local storage | `light` or `dark` | You clear site data |

The **token** has the form `<data>.<signature>`. The data part is base64-encoded JSON such
as `{"sub":"you@example.com","exp":1795500000}`: the user's email and an expiry time. The
signature is made with `data/users.key`, so a token can't be forged or edited without that
key.

### 4.6 Optional Postgres database

Only used when `RETRIEVAL_BACKEND=postgres` (section 8). The tables are defined in
`db/schema.sql`. The main one is `chunks`, which holds the same passages as the corpus
plus an `embedding vector(384)` column. Other tables (`app_users`, `conversations`,
`messages`, `vitals_log`, `expiry_items`) are prepared for future features and are not
used yet.

To open an SQL prompt inside the running container:

```powershell
docker exec -it healthdesk-db psql -U healthdesk -d healthdesk
```

Then try these:

```sql
\dt                                                -- list tables
SELECT COUNT(*) FROM chunks;                       -- number of passages
SELECT chunk_id, doc_title, section FROM chunks LIMIT 10;
\q                                                 -- quit
```

Connection details for a graphical tool such as pgAdmin or DBeaver:

| Field | Value |
|---|---|
| Host | `localhost` |
| Port | `5433` |
| Database | `healthdesk` |
| User | `healthdesk` |
| Password | `healthdesk_dev` (local development only, from `docker-compose.yml`) |

---

## 5. Configuration

Edit `.env` to change behaviour without touching the code. Restart the server after
changing it. When starting from a terminal, keep `--env-file .env` in the command, or the
file is ignored. VS Code's F5 loads it automatically.

| Setting | Default | Effect |
|---|---|---|
| `RETRIEVER` | `dense` | Which retriever serves the app: `dense`, `bm25` or `hybrid` |
| `SIMILARITY_THRESHOLD` | `0.35` | Below this best-match score, a question is marked *not covered* |
| `TOP_K` | `3` | Number of passages returned |
| `RETRIEVAL_BACKEND` | `memory` | `memory` needs no database; `postgres` needs Docker (see below) |
| `AUTH_SECRET` | empty | Token signing key. If empty, one is generated at `data/users.key` |
| `AUTH_TOKEN_TTL_HOURS` | `12` | How long a sign-in lasts |

> The threshold only makes sense for `dense`, whose cosine scores range from 0 to 1. Hybrid
> RRF scores sit near 1/60, so recalibrate the threshold if you switch retrievers.

---

## 6. Evaluation (results for the report)

Run the full comparison of all four retrievers:

```powershell
.\.venv\Scripts\python.exe eval\run_eval.py --dense
```

To also save the table as CSV:

```powershell
.\.venv\Scripts\python.exe eval\run_eval.py --dense --csv results.csv
```

**Metrics**

- **R@k (Recall / Hit Rate @ k):** fraction of questions where a correct passage appears in the top *k*.
- **MRR@5:** mean reciprocal rank of the first correct passage. It rewards ranking the right passage first.
- **AUC:** probability that an answerable question scores higher than an out-of-scope one.
  1.0 means perfectly separable, and 0.5 means no better than chance. This measures how well
  a refusal threshold *can* work.

**Results** (run on 23 Nov 2026: 55 passages from 11 documents, 48 questions with 40 scored and 8 out-of-scope)

| Retriever | R@1 | R@3 | R@5 | MRR@5 | AUC |
|---|---|---|---|---|---|
| Keyword overlap (baseline) | 0.450 | 0.625 | 0.775 | 0.560 | 0.767 |
| BM25 | 0.450 | 0.750 | 0.850 | 0.598 | 0.859 |
| **Dense (MiniLM)** | **0.925** | **1.000** | **1.000** | **0.963** | 0.853 |
| Hybrid (RRF) | 0.775 | 0.925 | 0.950 | 0.847 | 0.781 |

Recall@3 by question type:

| Retriever | Emergency | In-corpus | Paraphrase |
|---|---|---|---|
| Keyword overlap | 0.333 | 0.800 | 0.333 |
| BM25 | 0.333 | 0.880 | 0.583 |
| Dense | 1.000 | 1.000 | 1.000 |
| Hybrid RRF | 0.667 | 0.960 | 0.917 |

**Finding:** dense retrieval clearly wins on this corpus. The gap is largest on paraphrased
questions, where users don't use the document's exact words. Hybrid fusion weights BM25
equally with dense, so it drags the stronger retriever down. That is why the app uses
`dense` by default. Re-run this command after any corpus change, because the numbers depend
on the documents.

---

## 7. Adding a health document

1. Copy the template:

```powershell
copy data\TEMPLATE.md data\corpus\new-topic.md
```

2. Fill in the front matter (`doc_id`, `title`, `source_name`, `source_url`, `license`,
   `last_reviewed`) and write the content under `## ` section headings. Each section
   becomes one or more retrievable passages.
3. Lint the new document:

```powershell
.\.venv\Scripts\python.exe verify_setup.py
```

4. Delete the `data\index` folder and restart the server so the index is rebuilt (see 4.4). Then add questions about the new topic to
   `eval/goldset.jsonl` and re-run the evaluation.

Passages without an `http(s)` source URL are counted as *unsourced*. The app shows a
"Demo content" banner until every passage has a verified source.

---

## 8. Optional: Postgres + pgvector

Not needed to run the app. The default `memory` mode builds the index at startup. To use a
real vector database, install Docker Desktop and run these commands.

1. Start Postgres with pgvector:

```powershell
docker compose up -d
```

2. Load the corpus into the database:

```powershell
.\.venv\Scripts\python.exe backend\db.py --seed
```

3. Check the database results match memory mode:

```powershell
.\.venv\Scripts\python.exe backend\db.py --parity
```

Then set `RETRIEVAL_BACKEND=postgres` in `.env` and restart the server.

---

## 9. Troubleshooting

| Problem | Fix |
|---|---|
| `did not find executable at C:\Users\...\python.exe` | The `.venv` came from another computer. Recreate it (section 3, steps 1 and 2) |
| `py` is not recognised, or setup says *Python 3.10 or newer was not found* | Install Python from python.org and tick **Add python.exe to PATH**, then run setup again |
| *Windows protected your PC* when double-clicking a `.bat` file | Click **More info** → **Run anyway**. Windows shows this for any script downloaded from the internet |
| The black window opens and closes instantly | Open the folder, click the address bar, type `cmd`, press Enter, then type `setup_windows.bat` to read the error |
| Setup fails during *Installing packages* | Check the internet connection and run setup again. It continues where it stopped |
| Browser didn't open by itself | Open the address printed in the black window, e.g. http://localhost:8000 |
| Page says *Service unreachable* | The server isn't running. Start it again and keep the terminal open |
| `Address already in use` / port 8000 busy | Use another port, such as `--port 8001`, and open http://localhost:8001 |
| First start is slow | The embedding model is downloading. Later starts are fast and work offline |
| *Email or password is incorrect* | Accounts are local to this computer. Create a new one with **Create an account** |
| `/docs` returns `Sign in to continue` | Expected: the API requires a bearer token |
| Changes in `.env` have no effect | Start the server with `--env-file .env` (section 3), then restart it |
| Edited a document but results didn't change | Delete `data\index` and restart (section 4.4) |
| Forgot a password | Passwords can't be recovered. Delete the account (section 4.2) and register again |

---

## 10. Limitations and future work

**Current limitations**

- **Retrieval only.** The system returns passages but does not yet generate a written
  answer with an LLM. This is deliberate: retrieval quality is validated first.
- **Small corpus** (11 documents, 55 passages), and some passages still lack verified sources.
- Lab reference ranges are typical adult values and vary between laboratories.
- Symptom review matches reading material. It does not perform clinical diagnosis.

**Planned next steps**

- A grounded answer-generation layer (`/chat`) with a refusal guardrail and citations
- An emergency-keyword override that always shows urgent-care guidance
- A larger, fully sourced corpus and gold set
- Threshold calibration against the out-of-scope question bucket

---

## 11. Project structure

```
healthdesk-cdf/
├─ backend/
│   ├─ api.py          FastAPI server: auth, search, diagnostics, serves the UI
│   ├─ ingest.py       corpus loader and section-aware chunker
│   ├─ retrievers.py   keyword, BM25, dense and hybrid retrievers
│   └─ db.py           optional Postgres + pgvector backend
├─ frontend/
│   └─ index.html      the web interface (no build step)
├─ data/
│   ├─ corpus/         health documents, one Markdown file per topic
│   ├─ index/          embedding cache (auto-created, safe to delete)
│   ├─ TEMPLATE.md     template for new documents
│   ├─ users.sqlite3   local accounts (auto-created, not in git)
│   └─ users.key       session signing secret (auto-created, not in git)
├─ eval/
│   ├─ goldset.jsonl   labelled evaluation questions
│   └─ run_eval.py     retrieval evaluation harness
├─ db/schema.sql       Postgres schema (optional)
├─ docs/               plan, design notes, runbook
├─ docker-compose.yml  Postgres + pgvector container (optional)
├─ requirements.txt    Python dependencies
├─ .env.example        settings template (copy to .env)
├─ verify_setup.py     setup and corpus checker
├─ inspect_data.py     read-only viewer for accounts, documents and cache
├─ run_app.py          launcher: starts the server and opens the browser
├─ setup_windows.bat   one-time setup (Windows)      ├─ setup_mac.sh   (macOS/Linux)
├─ start_windows.bat   start the app (Windows)       ├─ start_mac.sh   (macOS/Linux)
├─ make_share_zip.py   builds dist/HealthDesk.zip to send to someone
└─ PROJECT_GUIDE.md    this guide
```

---

## 12. Presentation guide and demo script

### The day before

1. Run the setup on **the laptop you will present from**, with internet.
2. Run `start_windows.bat` once, create your demo account, and try every page below.
3. After that, no internet is needed. Everything runs on the laptop.

### Just before presenting

- Start the app and sign in **before** you go on stage. Sign-in lasts 12 hours.
- Use browser zoom (`Ctrl` and `+`) so the audience can read the screen.
- The moon button in the sidebar switches dark mode, if the projector looks washed out.

### Suggested 5-minute demo

| # | Page | Do this | Point to make |
|---|---|---|---|
| 1 | Sign-in screen | Show it briefly | Accounts are local, and passwords are stored as salted hashes, never in plain text |
| 2 | **Ask a question** | Click the example *How is BMI calculated?* | The **green banner** means it's covered. Show the **match-strength bar** against the threshold, and the source card with its document and score |
| 3 | Ask a question | Click *What is the capital of Australia?* | The **orange banner** means it's not covered. **The system refuses instead of guessing**, which is the core idea of the project |
| 4 | Ask a question | Type *why do I feel thirsty and pee a lot?* | It finds the **type 2 diabetes symptoms** passage, though the question shares no words with it. Dense embeddings match **meaning**, not keywords |
| 5 | **Symptom review** | Select *High fever* + *Rash*, then click *Find relevant information* | The best match is shown with its source. It is reading material, **not a diagnosis** |
| 6 | **Lab report reader** | *Platelet count* → `95000` → Analyze | Flagged **Below normal range**, with the value pinned on the range bar and related info retrieved (e.g. dengue) |
| 7 | **Health profile** | Type *Type 2 diabetes* | It stays in the browser only and is added to symptom and lab searches |
| 8 | **About the system** | Show the stats and the 4-step pipeline | Use this page to explain **Embed → Retrieve → Check → Show** |
| 9 | Results table (section 6) | Show it on a slide | Dense retrieval: **R@3 = 1.000, MRR = 0.963**, vs BM25's 0.750 and 0.598 |

### Likely questions and short answers

- **"Why not just use ChatGPT?"** A general chatbot can invent answers with no source.
  HealthDesk only answers from reviewed documents, shows where each answer came from, and
  refuses when its documents don't cover the question.
- **"What is RAG?"** Retrieval-Augmented Generation. First *retrieve* relevant passages,
  then (in the planned next stage) *generate* an answer only from them. This project
  builds and evaluates the retrieval half.
- **"What is the threshold?"** The minimum similarity score (0.35) a passage needs before
  the question counts as covered. Below it, the system declines to answer.
- **"Does it need the internet?"** Only during setup. The AI model runs on the laptop itself.
- **"Is my data safe?"** Accounts stay on the device. The health profile never leaves the
  browser tab.

---

## 13. Sharing this project with someone else

**Never send the project folder itself as-is.** It contains things that must not be
shared, or that won't work on another computer:

- `data/users.sqlite3`: everyone's account emails (private)
- `data/users.key` and `.env`: secrets
- `.venv`: tied to this computer's Python. It breaks on any other machine
- caches and personal folders

Instead, build a clean package, which takes about 1 second:

```powershell
.\.venv\Scripts\python.exe make_share_zip.py
```

This creates **`dist\HealthDesk.zip`** (about 120 KB) containing only the project files.
Send it any way you like: email attachment, Google Drive, WhatsApp, or a USB stick. The
receiver:

1. Right-clicks the zip → **Extract All**. *Don't run it from inside the zip.* Extract it
   to a simple path such as the Desktop.
2. Opens the extracted `HealthDesk` folder and follows the **Quick start** at the top of
   this guide.

*Alternative:* push the project to a private GitHub repository and add your friend as a
collaborator. They then use **Code → Download ZIP**. The `.gitignore` already keeps the
private files out of git.
