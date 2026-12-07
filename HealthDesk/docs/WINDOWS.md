# Windows runbook: steps 1 to end, PowerShell only

No WSL, no Linux terminal. Every command below runs in **PowerShell**.

One honest caveat before you start. Everything in this project runs natively on
Windows **except Docker Desktop, which itself runs on a WSL2 backend.** You never
open a Linux shell or type a Linux command, but installing Docker Desktop does
install WSL2 underneath. If you want to avoid WSL entirely, Phase 1 below gives
you a fully working project with no database at all, and it is the right place to
start regardless.

---

## Phase 0. Install the tools

### Python 3.12

Download from python.org. In the installer, **tick "Add python.exe to PATH"**
before clicking Install. Miss that box and every command below fails with
"python is not recognized".

Do not use Python 3.13. Some machine-learning wheels still lag behind it.

Verify in a **new** PowerShell window:

```powershell
py --version
```

Expect `Python 3.12.x`. Use `py` rather than `python` on Windows; the `python`
alias can be hijacked by the Microsoft Store stub.

### Enable long paths

Do this now, not after it breaks. PyTorch installs files with paths longer than
Windows' legacy 260-character limit, and the failure message does not mention
path length.

Open PowerShell **as Administrator**, once:

```powershell
Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" `
  -Name "LongPathsEnabled" -Value 1
```

Then close that admin window. Everything else is a normal user shell.

### Node.js 20 LTS

Download the LTS installer from nodejs.org. Verify:

```powershell
node --version
npm --version
```

### Git and VS Code

Install Git from git-scm.com (accept the defaults) and VS Code from
code.visualstudio.com.

### Do NOT install Docker yet

Phase 1 does not need it. Come back to Phase 3 when you get there.

---

## Phase 1. Project running, no database

### Step 1. Create the folder

Do not put this in Desktop, Documents, OneDrive, or Google Drive. Cloud sync
clients try to upload `node_modules` and `.venv`, which contain tens of thousands
of small files, and you get locked files and half-finished installs.

```powershell
cd $HOME
mkdir healthdesk
cd healthdesk
git init
pwd
```

`pwd` should print something like `C:\Users\YourName\healthdesk`. Every later
command assumes you are in that folder.

### Step 2. Unpack the project into the root

```powershell
cd $HOME\healthdesk
Expand-Archive -Path "$HOME\Downloads\healthdesk-rag.zip" -DestinationPath .
```

The zip contains a folder, so its contents land one level too deep. Flatten it:

```powershell
Move-Item -Path .\healthdesk-rag\* -Destination . -Force
Move-Item -Path .\healthdesk-rag\.* -Destination . -Force -ErrorAction SilentlyContinue
Remove-Item .\healthdesk-rag -Recurse -Force
Get-ChildItem -Force
```

The second `Move-Item` handles the dotfiles: `.gitignore`, `.env.example`,
`.vscode`. **[Certain]** Skipping it means VS Code has no launch configurations
and you will not understand why.

`Get-ChildItem -Force` must show `backend`, `data`, `db`, `eval`, `.vscode`,
`docker-compose.yml`, `requirements.txt`, `verify_setup.py`, `RUNBOOK.md`.

### Step 3. Unpack the Next.js app into web\

```powershell
cd $HOME\healthdesk
Expand-Archive -Path "$HOME\Downloads\healthai-rag.zip" -DestinationPath .
Move-Item -Path .\healthai-rag -Destination .\web
Get-ChildItem .\web
```

`Get-ChildItem .\web` must show `app`, `components`, `lib`, `package.json`. If it
shows a single folder called `healthai-rag`, you nested it one level too deep:

```powershell
Move-Item .\web\healthai-rag\* .\web\ -Force
Remove-Item .\web\healthai-rag -Recurse -Force
```

Do not copy `healthdesk-rag-prototype_jsx.txt` anywhere. It is retired.

### Step 4. Create the virtual environment

```powershell
cd $HOME\healthdesk
py -m venv .venv
```

Activate it. If PowerShell refuses with "running scripts is disabled", run the
`Set-ExecutionPolicy` line once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\.venv\Scripts\Activate.ps1
```

Your prompt should now start with `(.venv)`. **You must do this in every new
terminal.** Forgetting is the single most common cause of
`ModuleNotFoundError` later.

### Step 5. Install Python dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

This pulls PyTorch as a dependency of sentence-transformers: roughly 2 GB, five
to fifteen minutes on a decent connection. It happens once.

If it fails with a message about paths, you skipped the long-paths step in
Phase 0. Do it, open a fresh PowerShell, reactivate, and retry.

Verify:

```powershell
python -c "import sentence_transformers, fastapi, psycopg, pgvector; print('deps ok')"
```

### Step 6. Environment file

```powershell
Copy-Item .env.example .env
notepad .env
```

Confirm two lines and change nothing else for now:

```
RETRIEVAL_BACKEND=memory
SIMILARITY_THRESHOLD=0.35
```

`RETRIEVAL_BACKEND=memory` is what makes Phase 1 work with no database. The API
loads the corpus and embeds it at startup instead of querying Postgres.

`.env` is gitignored. Never commit it, never screenshot it into your report.

### Step 7. Verify the layout

```powershell
python verify_setup.py
```

LAYOUT and DEPS should now be all PASS. CORPUS will fail on missing source URLs,
because the six seed documents I wrote have `source_url: PENDING`. That is a real
failure and it is your Phase 4 work, not a setup error.

### Step 8. Run the evaluation harness

```powershell
python backend\ingest.py
```

Expect `30 chunks from 6 documents`.

```powershell
python eval\run_eval.py
```

Expect a table with `keyword_overlap` and `bm25` rows. No model download, no
network.

Now the full version:

```powershell
python eval\run_eval.py --dense --csv results.csv
```

First run downloads all-MiniLM-L6-v2, about 90 MB, cached under
`$HOME\.cache\huggingface`. Embeddings cache to `data\index\`. **Delete
`data\index\` whenever you edit the corpus** or you score stale vectors:

```powershell
Remove-Item .\data\index -Recurse -Force
```

`results.csv` is your ablation table. It goes in the paper.

### Step 9. Start the retrieval API

```powershell
cd $HOME\healthdesk\backend
python -m uvicorn api:app --reload --port 8000
```

Two details that matter. Run it from inside `backend\`, because `api:app` is
resolved relative to the working directory. And use `python -m uvicorn` rather
than bare `uvicorn`, because the `uvicorn.exe` shim is not always on PATH inside
a Windows venv.

Leave this terminal running. Open a **second** PowerShell to test:

```powershell
curl.exe http://localhost:8000/health
```

Expect `{"status":"ok","backend":"memory","chunks":30,"threshold":0.35}`.

If `curl.exe` is missing, use:

```powershell
Invoke-RestMethod http://localhost:8000/health
```

Better: open **http://localhost:8000/docs** in your browser. FastAPI generates a
live test interface for free. Expand `POST /search`, click "Try it out", and send:

```json
{ "query": "is yoga alone enough to keep my heart healthy", "k": 3 }
```

That is the paraphrase query sparse retrieval fails and dense retrieval should
handle. Watch which chunks come back and what the scores are.

### Step 10. Open in VS Code

```powershell
cd $HOME\healthdesk
code .
```

Accept the recommended extensions when prompted. Then `Ctrl+Shift+P`,
"Python: Select Interpreter", pick the entry containing `.venv`. Without this,
VS Code lints against system Python and marks working imports as missing.

Press **F5** and choose "API: uvicorn (reload)" instead of typing the uvicorn
command by hand. Breakpoints work.

`Ctrl+Shift+P` then "Tasks: Run Task" gives you `verify setup`,
`corpus: chunk stats`, `eval: full ablation`, and `web: dev server`.

**Phase 1 is complete.** You have a working retrieval system, measured, with no
database and no cloud account.

---

## Phase 2. The web app

### Step 11. Install Node dependencies

```powershell
cd $HOME\healthdesk\web
npm install
```

### Step 12. Front-end environment

```powershell
cd $HOME\healthdesk\web
Copy-Item .env.local.example .env.local
notepad .env.local
```

You need one line for now:

```
NEXT_PUBLIC_API_BASE=http://localhost:8000
```

Delete `VOYAGE_API_KEY` and the Supabase keys. Those code paths are being
removed in the next step.

### Step 13. Three edits to the app

**1. Repoint the chat call.** In `components/ChatWidget.jsx`, the fetch currently
targets `/api/chat`. Change it to `${process.env.NEXT_PUBLIC_API_BASE}/search`
and render the returned `sources` array: `doc_title`, `section`, `score`,
`source_url`.

**2. Delete the superseded files.**

```powershell
cd $HOME\healthdesk\web
Remove-Item lib\supabaseAdmin.mjs, lib\embeddings.mjs, lib\knowledgeBase.mjs -Force
Remove-Item scripts\seed.mjs -Force
Remove-Item supabase -Recurse -Force
```

Their jobs now belong to `backend\db.py` and `backend\ingest.py`. Keeping both
means two divergent retrieval implementations, which is the exact bug this
architecture exists to prevent.

**3. Delete or proxy `app\api\chat\route.js`.** Its refusal logic was the best
idea in that codebase and it now lives in Python. If your front-end teammate
prefers calling a Next.js route, make it forward to FastAPI rather than
reimplement anything.

`HealthDesk_App.jsx` already has your four product tabs built: home, vitals,
expiry, yoga. Merge it in as the app shell and mount the chat widget inside it.
That is finished work; do not rewrite it.

### Step 14. Run it

Terminal 1 (from `backend\`, venv active):

```powershell
python -m uvicorn api:app --reload --port 8000
```

Terminal 2 (from `web\`):

```powershell
npm run dev
```

Open http://localhost:3000 and test three things, in this order, because they
exercise three different paths:

1. **In scope:** "how is BMI calculated" — should return chunks with citations.
2. **Out of scope:** "what is the capital of Australia" — top score should fall
   below 0.35, so `grounded` comes back false.
3. **Follow-up:** ask "what is PCOS", then "does it affect blood sugar" — this
   will probably fail. It is the query-rewriting bug: the follow-up retrieves on
   the raw last message with no knowledge of PCOS. Confirm it yourself. It
   becomes a fixed problem in the guardrails phase and a paragraph in your
   discussion section.

If the browser console shows a CORS error, check `allow_origins` in
`backend\api.py` matches `http://localhost:3000`.

---

## Phase 3. Postgres, when you need it

You do **not** need this to run the project, to produce your evaluation numbers,
or to demo the chat. You need it for two reasons: the deck promises a vector
store, and the product screens (vitals log, expiry items, conversation history)
need somewhere to persist data.

Three options, ranked.

**Option A, Docker Desktop. Recommended.** Install from docker.com, accept the
WSL2 backend when prompted, reboot, launch Docker Desktop and leave it running.
Then:

```powershell
cd $HOME\healthdesk
docker compose up -d
docker compose ps
```

The schema in `db\schema.sql` is applied automatically the first time the volume
is created. Nothing to run by hand.

**Option B, native PostgreSQL.** Install PostgreSQL 16 from the EDB installer,
then build `pgvector` from source with Visual Studio Build Tools. **[Likely]**
this costs you an afternoon and produces the same result as Option A. Only do it
if Docker is blocked on your machine.

**Option C, skip it.** Stay on `RETRIEVAL_BACKEND=memory`, note the vector store
as future work in your report, and spend the time on the corpus instead.
Defensible, and **[Guessing]** a better use of your remaining weeks than
infrastructure.

### Step 15. Seed and verify (Option A only)

```powershell
cd $HOME\healthdesk
.\.venv\Scripts\Activate.ps1
python backend\db.py --seed
python backend\db.py --parity
```

`--parity` compares the database results against the in-memory results on four
queries. They must match exactly. A mismatch means the seed is stale or the SQL
is wrong, and you want to learn that from a check rather than from a wrong answer
during your demo.

Then flip the API over:

```powershell
notepad .env      # RETRIEVAL_BACKEND=postgres
```

Restart uvicorn. `GET /health` should now report `"backend":"postgres"`.

---

## Daily loop

Three terminals, all with the venv active where Python is involved.

| Terminal | Directory | Command |
|---|---|---|
| 1 | `healthdesk\backend` | `python -m uvicorn api:app --reload --port 8000` |
| 2 | `healthdesk\web` | `npm run dev` |
| 3 | `healthdesk` | your actual work |

After **every** corpus edit, in this order:

```powershell
Remove-Item .\data\index -Recurse -Force
python verify_setup.py
python eval\run_eval.py --dense --csv results.csv
python backend\db.py --seed      # only if using Postgres
python backend\db.py --parity    # only if using Postgres
```

Run those before every supervisor meeting so the numbers you quote are the
numbers your code currently produces.

---

## Windows command translations

| Linux | PowerShell |
|---|---|
| `source .venv/bin/activate` | `.\.venv\Scripts\Activate.ps1` |
| `rm -rf data/index` | `Remove-Item .\data\index -Recurse -Force` |
| `cp a b` | `Copy-Item a b` |
| `mv a b` | `Move-Item a b` |
| `cat file` | `Get-Content file` |
| `ls -a` | `Get-ChildItem -Force` |
| `unzip x.zip` | `Expand-Archive x.zip -DestinationPath .` |
| `curl url` | `curl.exe url` or `Invoke-RestMethod url` |
| `export X=1` | `$env:X = "1"` |
| `which python` | `Get-Command python` |

Forward slashes work in most PowerShell paths, so you can often paste Linux-style
paths and they resolve. The exceptions are the backslash-only cases above.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `python is not recognized` | PATH box unticked at install | Reinstall Python with "Add to PATH", or use `py` |
| Microsoft Store opens when you type `python` | Store alias stub | Use `py`, or disable the alias in App execution aliases |
| `running scripts is disabled on this system` | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| pip fails partway through torch | Long path limit | Enable LongPathsEnabled, new shell, retry |
| `ModuleNotFoundError: sentence_transformers` | venv not activated in this terminal | `.\.venv\Scripts\Activate.ps1` |
| `ModuleNotFoundError: ingest` | Wrong working directory | Run uvicorn from `backend\`, other scripts from the root |
| `uvicorn : command not found` | Shim not on PATH | `python -m uvicorn ...` |
| Import squiggles in VS Code but scripts run fine | Wrong interpreter selected | Python: Select Interpreter, pick `.venv`, reload window |
| Escape codes like `[32m` printed literally | Legacy console | Use Windows Terminal; the script now auto-detects and disables colour |
| `EADDRINUSE` / port 8000 busy | Old uvicorn still running | Close that terminal, or `--port 8001` and update `NEXT_PUBLIC_API_BASE` |
| CORS error in browser console | Origin not allowed | Check `allow_origins` in `backend\api.py` |
| Eval numbers unchanged after editing corpus | Stale embedding cache | `Remove-Item .\data\index -Recurse -Force` |
| `connection refused` on 5433 | Docker Desktop not running | Launch Docker Desktop, `docker compose up -d` |
| `relation "chunks" does not exist` | Volume created before the schema file existed | `docker compose down -v; docker compose up -d` |
