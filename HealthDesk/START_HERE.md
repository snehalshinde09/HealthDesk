# Start here

Re-entry document, written 19 August 2026. Read this before touching anything
else. It takes three minutes and replaces re-reading the other five documents.

---

## Nothing needs rebuilding

The project scaffold is complete, tested, and in this folder. Verified working on
19 August:

```
corpus: 30 chunks | goldset: 48 questions (40 scored, 8 out-of-scope)

retriever             R@1    R@3    R@5   MRR@5     sep
keyword_overlap     0.475  0.675  0.800   0.588    0.36
bm25                0.475  0.775  0.850   0.626    3.71
```

Starting over would cost you a week reproducing work that already exists. Do not
do it. What follows is re-entry, not a rebuild.

### What exists

| Component | State |
|---|---|
| Section-aware chunker (`backend/ingest.py`) | Working |
| Four retrievers: keyword baseline, BM25, dense, hybrid RRF (`backend/retrievers.py`) | Working |
| Evaluation harness with Hit Rate@k, MRR, score separation (`eval/run_eval.py`) | Working |
| Gold set, 48 questions across four buckets (`eval/goldset.jsonl`) | Needs growing |
| Postgres + pgvector schema and seeder (`db/schema.sql`, `backend/db.py`) | Written, not yet run by you |
| FastAPI retrieval service (`backend/api.py`) | Written, not yet run by you |
| Dev container, VS Code tasks and launch configs | Written, not yet run by you |
| Corpus, 6 documents | **Placeholder. Every `source_url` is PENDING.** |
| Emergency override, query rewriting, LLM generation | **Not built. Weeks 6 and 7.** |
| Next.js front end wired to the API | **Not done. Needs `web/` unpacked.** |

### What does not exist and is now urgent

1. **Supervisor sign-off** on the deck changes in `DECK_RECONCILIATION.md`. This
   was Gate G1, due 18 August. It is now overdue and it blocks corpus work,
   because if the panel insists on keeping symptom-photo analysis you are
   building something different.
2. **A real corpus.** Six placeholder documents I wrote as scaffolding. This is
   the only thing standing between you and a results chapter.

---

## The week you lost

You are 20 days from Gate G2, not 27. The corpus window was three weeks and is
now under three.

**Recommendation: hold the 8 September date and reduce the target**, rather than
slipping the date. Reason: every downstream gate depends on G2, and the only
slack in the whole plan is one week in mid-November reserved for rehearsal.
Spending it now leaves nothing for the demo failing in practice, which it will.

Revised G2 target:

| Original | Revised |
|---|---|
| 300+ chunks | 250 chunks |
| 100 gold questions | 80 gold questions |
| by 8 September | by 8 September, unchanged |

Add the remaining 20 questions during week 5 while the ablations run. Labelling
20 questions is an evening; re-planning the back half of the project is not.

If the corpus is under 180 chunks on 8 September, take the fallback in `PLAN.md`:
cut the generation layer entirely and submit a retrieval-only study. That is a
complete final-year project. A thin chatbot is not.

---

## Today, in order

**1. Send the supervisor email.** Draft is ready; four approvals needed. Do this
first because it can sit in someone's inbox while you work.

**2. Get the environment running.** One hour, mostly unattended. Steps below.

**3. Assign the corpus.** Two of the four of you, by name, today. Shortlist ten
MedlinePlus or NIH pages; both are public domain so there is no licensing
question to resolve first.

Do not start writing code. There is no code task on the critical path this week.

---

## Environment setup

Four installs. You do **not** need Python or Node on your machine; the dev
container supplies both.

### Check the machine first

15 GB free disk, 8 GB RAM minimum, Windows 10 build 19044+ or Windows 11.
A laptop that fails these uses the native path in `WINDOWS.md` instead. Find out
now, not on Sunday.

### Install

1. **Docker Desktop** from docker.com. Keep "Use WSL 2" ticked. Reboot. Launch
   it and leave it running. Verify: `docker run --rm hello-world`.
2. **VS Code** from code.visualstudio.com.
3. **Dev Containers** extension in VS Code (`Ctrl+Shift+X`). The only extension
   you install by hand; the rest arrive inside the container.
4. **Git** from git-scm.com, all defaults.

### Folder

Not in Desktop, Documents, OneDrive, or Google Drive. Cloud sync fights
`node_modules`.

```powershell
cd $HOME
mkdir healthdesk
cd healthdesk
git init

Expand-Archive -Path "$HOME\Downloads\healthdesk-rag.zip" -DestinationPath .
Move-Item -Path .\healthdesk-rag\* -Destination . -Force
Move-Item -Path .\healthdesk-rag\.* -Destination . -Force -ErrorAction SilentlyContinue
Remove-Item .\healthdesk-rag -Recurse -Force

Expand-Archive -Path "$HOME\Downloads\healthai-rag.zip" -DestinationPath .
Move-Item -Path .\healthai-rag -Destination .\web

Get-ChildItem -Force
```

The second `Move-Item` moves the dotfiles. Skip it and `.devcontainer` never
arrives, VS Code never offers to reopen in a container, and you conclude the zip
is broken.

You should see: `.devcontainer`, `.vscode`, `backend`, `data`, `db`, `eval`,
`web`, `docker-compose.yml`, `verify_setup.py`.

### Open

```powershell
code .
```

Click "Reopen in Container" when prompted, or `Ctrl+Shift+P` then
"Dev Containers: Reopen in Container". Then wait 15 to 25 minutes while it
installs Python deps, Node deps, and starts Postgres.

### Prove it works

In the container terminal:

```bash
python verify_setup.py
python eval/run_eval.py
```

LAYOUT and DEPS all PASS. CORPUS fails on missing source URLs, which is correct
output, not a setup error. The eval table should match the numbers at the top of
this document.

Then press **F5** and pick **"Full stack: API + web"**.

Once that works you are finished installing for the rest of the project.

---

## Adding your first real corpus document

```bash
cp data/TEMPLATE.md data/corpus/hypertension.md
code data/corpus/hypertension.md
python verify_setup.py
```

Fill every front matter field. Use `## ` headers only. Sections of 40 to 200
words. Paraphrase, never paste. Sources: MedlinePlus and NIH are public domain,
WHO fact sheets need attribution under CC BY-NC-SA, ICMR matters for
India-specific screening ages, and WebMD, Healthline, Mayo and UpToDate are off
limits.

After every corpus edit, run the chained VS Code task
**"REGRESSION: run before every supervisor meeting"**, or by hand:

```bash
rm -rf data/index
python verify_setup.py
python eval/run_eval.py --dense --csv results.csv
```

---

## Which document to read when

| Question | Document |
|---|---|
| What do I do today | this file |
| What are the dates and gates | `PLAN.md` |
| What must change in the deck | `DECK_RECONCILIATION.md` |
| How do I run things step by step | `RUNBOOK.md` |
| Windows without Docker | `WINDOWS.md` |
| Why is the code built this way | `README.md` |
| How do I add a corpus document | `data/TEMPLATE.md` |


##Start procedure##

Run HealthDesk in VS Code
1. Open the project folder in VS Code: C:\Users\Snehal\Desktop\healthdesk-cdf.
2. Open Terminal → New Terminal and run:

cd backend
..\.venv\Scripts\Activate.ps1
python -m uvicorn api:app --reload --port 8000

.\start_windows.bat 
python run_app.py


#1

cd .\HealthDesk
.\setup_windows.bat