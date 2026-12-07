# Runbook: getting HealthDesk running in VS Code

Follow in order. Every step has a check. If a check fails, stop and fix it there
rather than continuing, because errors downstream will be confusing.

**Honesty note:** steps 1 to 3 and 6 to 9 I could not execute in the environment
where this code was written, because it has no network access and no Docker. The
Python that runs without a database (`ingest.py`, `retrievers.py`, `run_eval.py`)
is tested and working. `db.py` and `api.py` are written but you will be the first
person to run them. Expect one or two small fixes; the errors will be legible.

---

## Target architecture

```
web/          Next.js UI          :3000   ->  calls the Python service
backend/      FastAPI + retrieval :8000   ->  owns embeddings and queries
db (docker)   Postgres + pgvector :5433   ->  chunks + app data
eval/         offline harness              ->  imports the same retrieval code
data/corpus/  markdown files               ->  single source of truth
```

One embedding model, in Python, used by both the live service and the eval
harness. That is the point of this layout: if the app embedded with one model and
the paper measured another, every number in the paper would describe a different
system than the one you demo.

---

## Step 0. Install prerequisites

- **Python 3.11 or 3.12.** Not 3.13; some ML wheels lag behind it.
  Check: `python3 --version`
- **Node.js 20 LTS or newer.** Check: `node --version`
- **Docker Desktop.** Start it and leave it running. Check: `docker --version`
- **VS Code.**

On Windows you have two options. Native PowerShell works fine for everything in
this project; follow **WINDOWS.md**, which is a complete standalone runbook. WSL2
is the alternative and is marginally smoother for Docker work, but it is no longer
required. Note that Docker Desktop on Windows installs WSL2 as its backend either
way, so choosing PowerShell avoids using a Linux shell, not WSL itself.

The rest of this file uses Linux commands. Windows users should read WINDOWS.md
instead of translating as they go.

---

## Step 1. Lay out the repository

```bash
mkdir healthdesk && cd healthdesk
git init
```

Copy in what you have:

- Everything from the `healthdesk-rag` folder I gave you, into the repo root.
- The contents of your `healthai-rag` zip into a subfolder named `web/`.
- Do **not** copy `healthdesk-rag-prototype.jsx`. It is retired. Its retrieval
  logic now lives in `backend/retrievers.py` as the `keyword_overlap` baseline,
  which is the only part worth keeping.

Result:

```
healthdesk/
  .vscode/          settings, launch configs, tasks
  backend/          ingest.py retrievers.py db.py api.py
  data/corpus/       six seed markdown files
  data/TEMPLATE.md   copy this to add a new corpus document
  db/schema.sql
  eval/              goldset.jsonl run_eval.py
  web/               your Next.js app
  docker-compose.yml
  requirements.txt
  verify_setup.py    layout, dependency and corpus checks
  .env.example
  api.http
```

Then open the folder in VS Code: `code .`

VS Code will offer to install the recommended extensions from
`.vscode/extensions.json`. Accept. The ones that matter: Python, Pylance, Ruff,
Docker, SQLTools with the PostgreSQL driver, and REST Client.

**Check:**

```bash
python3 verify_setup.py
```

It checks the layout, the dependencies, and every corpus file's front matter.
Before Step 2 it will report the missing packages as failures; that is expected.
What matters now is that the LAYOUT group is all PASS.

---

## Step 2. Python environment

From the repo root:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

The first install downloads PyTorch and is large, roughly 2 GB, and takes a
while. It happens once.

In VS Code: `Ctrl+Shift+P` -> "Python: Select Interpreter" -> pick the one inside
`.venv`. If the import statements in `backend/db.py` show yellow squiggles after
this, reload the window.

**Check:**

```bash
python -c "import sentence_transformers, psycopg, fastapi; print('deps ok')"
```

---

## Step 3. Environment file

```bash
cp .env.example .env
```

Open `.env`. For now you only need the database URL, which is already correct for
the Docker setup. Leave `GEMINI_API_KEY` blank until you build generation.

`.env` is gitignored. **Never commit it.** If you ever paste a real API key into
a file that gets pushed to GitHub, the key is compromised and must be rotated,
because scrapers find public keys within minutes.

---

## Step 4. Verify the corpus and retrieval with no database at all

This works with zero infrastructure and confirms the core logic before you add
moving parts.

```bash
python backend/ingest.py
```

Expected: `30 chunks from 6 documents`, mean around 53 words.

```bash
python eval/run_eval.py --show-failures
```

Expected: the keyword_overlap and bm25 rows, with BM25 ahead on Recall@3 and far
ahead on separation.

```bash
python eval/run_eval.py --dense --csv results.csv
```

First run downloads the MiniLM model (about 90 MB) and caches embeddings to
`data/index/`. Watch the `paraphrase` column. **[Likely]** it jumps from 0.583 to
somewhere above 0.8. That delta is the central empirical result of your project.

**Check:** `results.csv` exists and has four rows.

---

## Step 5. Start Postgres

```bash
docker compose up -d
docker compose ps
```

`schema.sql` runs automatically the first time the volume is created, so the
tables and the pgvector extension already exist.

Port note: the compose file maps host **5433** to container 5432. If you already
have Postgres installed locally on 5432, this avoids the clash. If a port
conflict still appears, change the host side only, and update `DATABASE_URL`.

**Check, from the terminal:**

```bash
docker compose exec db psql -U healthdesk -d healthdesk -c "\dt"
docker compose exec db psql -U healthdesk -d healthdesk -c "select extname from pg_extension;"
```

You should see the seven tables and `vector` in the extension list.

**Check, from VS Code:** open the SQLTools panel in the sidebar, connect to
"healthdesk (local docker)", and browse the tables. This is much nicer than psql
for looking at data while you develop.

If the schema did not load, it is almost always because the volume already
existed from an earlier attempt. `docker compose down -v && docker compose up -d`
destroys the volume and re-runs the schema. The `-v` is the part that matters.

---

## Step 6. Seed the vector store

```bash
python backend/db.py --seed
```

This chunks the corpus, embeds every chunk with MiniLM, and writes 30 rows.

**Check:**

```bash
docker compose exec db psql -U healthdesk -d healthdesk \
  -c "select count(*), count(embedding) from chunks;"
```

Both counts should be 30. If `count(embedding)` is lower, the vector adaptation
failed, which means `register_vector` did not run.

Then confirm the database and in-memory paths agree:

```bash
python backend/db.py --parity
```

All four queries should PASS. A failure here means the seed is stale relative to
the corpus files, and re-seeding fixes it. **[Certain]** Run this check every
time you change the corpus. It is the cheapest way to catch the class of bug
where your paper measures one index and your demo queries another.

Try a live query:

```bash
python backend/db.py --query "at what age should mammograms start"
```

---

## Step 7. Start the API

Two ways.

Terminal:

```bash
cd backend
uvicorn api:app --reload --port 8000
```

VS Code, better for development: press `F5` and pick **"API: uvicorn (reload)"**.
You get breakpoints. Set one inside the `search` function and watch a real
request stop there. **[Likely]** this is the single most useful thing in this
runbook for actually understanding your own code.

By default the service uses the in-memory index. To route it through Postgres,
add `RETRIEVAL_BACKEND=postgres` to `.env` and restart.

**Check:** open `http://localhost:8000/docs`. FastAPI generates an interactive
page from the Pydantic models, and you can fire requests from it.

Or open `api.http` in VS Code and click "Send Request" above each block. Four
pre-written cases: in-corpus, paraphrase, out-of-scope, emergency. Compare the
`grounded` flag and the top score across all four. That comparison is what step 8
turns into a number.

---

## Step 8. Calibrate the threshold instead of guessing it

Your reference implementation has `SIMILARITY_THRESHOLD = 0.5` and its README
tells you to adjust it by feel. **[Certain]** Do not ship a hand-tuned constant
in a project whose central claim is about refusal behaviour. It is the one number
a reviewer will ask you to justify.

The procedure:

1. Run `python eval/run_eval.py --dense`. Note `mean_top_score_in_corpus` and
   `mean_top_score_out_of_scope` for the dense retriever.
2. Every threshold between those two values trades false refusals against
   ungrounded answers. Sweep it: for each candidate value, count how many
   answerable questions fall below it (false refusals) and how many out-of-scope
   questions rise above it (missed refusals).
3. In a health application, a missed refusal is worse than a false refusal.
   Weight accordingly and say so explicitly in the paper. That sentence is a
   design justification, and design justifications earn marks.
4. Put the sweep in a table or a plot. That is a figure.

The sweep script is a small addition to `run_eval.py` and a good task for
whoever owns evaluation. It is deliberately not written for you.

---

## Step 9. Wire the web app

```bash
cd web
npm install
npm run dev
```

Then three edits, in order of importance:

**1. Repoint the chat call.** In `components/ChatWidget.jsx`, the fetch currently
targets `/api/chat`. Point it at `${process.env.NEXT_PUBLIC_API_BASE}/search` for
now, and render the returned `sources` array. You will see real chunk text with
real scores in the UI.

**2. Delete the Supabase and Voyage code paths.** `lib/supabaseAdmin.mjs`,
`lib/embeddings.mjs`, `scripts/seed.mjs`, and `supabase/schema.sql` are all
superseded. Their jobs now belong to `backend/db.py`. Keeping both means two
divergent retrieval implementations, which is the bug this whole architecture
exists to prevent.

**3. Keep `app/api/chat/route.js` as a thin proxy or delete it.** Its refusal
logic was the best idea in that codebase and it now lives in Python. If your
frontend team prefers calling a Next.js route, make it forward to FastAPI rather
than reimplement anything.

`HealthDesk_App.jsx` has the four product tabs already built: home, vitals,
expiry, yoga. Merge it into `web/` as the app shell and mount the chat widget
inside it. That code is finished work; do not rewrite it.

**Check:** `http://localhost:3000` shows the UI, and asking a question returns
chunks with visible source titles and scores.

---

## Daily development loop

Three terminals, or three VS Code panels:

```
1. docker compose up -d          (once; leave running)
2. F5 -> "API: uvicorn (reload)"  (auto-reloads on save)
3. cd web && npm run dev          (auto-reloads on save)
```

After any corpus edit:

```bash
rm -rf data/index/                 # invalidate the embedding cache
python backend/db.py --seed
python backend/db.py --parity
python eval/run_eval.py --dense
```

Those four commands are your regression test. Run them before every supervisor
meeting so the numbers you quote are the numbers your code currently produces.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: ingest` | running a script from the wrong directory | run from repo root, or `cd backend` for uvicorn |
| `connection refused` on 5433 | Docker not running, or container not up | `docker compose ps`, then `docker compose up -d` |
| `relation "chunks" does not exist` | volume predates the schema file | `docker compose down -v && docker compose up -d` |
| `expected 384 dimensions, not 1024` | using the old Supabase schema | you are on the wrong schema; use `db/schema.sql` |
| Vector insert fails with a type error | `register_vector` not called | use `connect()` from `db.py`, never a raw `psycopg.connect` |
| CORS error in the browser console | frontend origin not allowed | check `allow_origins` in `api.py` matches your dev port |
| Parity check fails | seed is stale | re-run `--seed` after every corpus change |
| First eval run hangs | downloading the model | wait; it caches to `~/.cache/huggingface` |

---

## What is deliberately not built yet, and why

- **Generation and the guardrails.** A fluent answer over 30 placeholder chunks
  hides retrieval failures behind good prose. Corpus first.
- **Emergency override.** It must fire *before* retrieval, so a chest-pain
  message never competes for similarity with a BMI paragraph. Needs the corpus to
  be tested honestly.
- **Query rewriting for follow-ups.** Your prototype sends chat history but
  retrieves on the raw last message, so "and what about exercise for it?" loses
  the topic entirely. Real bug, needs fixing, needs generation in place first.
- **Vector index.** Commented out in `schema.sql` with the reason. IVFFlat is
  approximate and at your row count it would make retrieval slower and less
  exact.
- **Auth.** The tables reference `app_users` but nothing writes to them. Fine for
  a prototype; note it as a limitation rather than pretending otherwise.
