# HealthDesk: progress report

**Date:** 25 August 2026
**Student:** Bhakti, final year B.Tech Computer Science and Engineering
**Supervisors:** Prof. Isha Sood, Prof. Dinesh Bhadane
**Target submission:** November 2026
**Team size:** 1

---

## 1. Summary

The system runs end to end. A person can open a browser, ask a health question,
and see which documents were consulted, how closely each matched, and whether the
match was strong enough for the system to answer at all. The retrieval component
has been built four different ways and measured against a hand-labelled question
set, which produces the comparison table the paper is built around.

The corpus is the outstanding problem. All seven documents currently in it are
placeholder text with no verified sources, so every number below demonstrates that
the mechanism works rather than measuring anything publishable.

**One-line status:** engineering complete for the research core, content work not
started.

---

## 2. What the project claims

> A health information assistant that answers only from a reviewed corpus,
> declines measurably when the corpus does not cover a question, and demonstrates
> that hybrid or dense retrieval with a calibrated refusal threshold reduces
> ungrounded answers relative to a keyword baseline.

The claim is falsifiable, which is deliberate. The evaluation harness either
supports it or does not.

---

## 3. Architecture

Single folder, single Python environment, single server.

```
Browser (localhost:8000)
    │  POST /search
    ▼
FastAPI (backend/api.py)  ── also serves frontend/index.html
    │
    ▼
Retriever (backend/retrievers.py)
    │
    ├─ memory mode: corpus chunked and embedded at startup   [default]
    └─ postgres mode: pgvector nearest-neighbour search      [optional]
```

There is no separate frontend server, no Node, and no build step. The interface
is one HTML file that the API serves itself.

**Offline capable.** Embeddings run locally through sentence-transformers, so the
whole retrieval path works with the network disconnected. This was a deliberate
choice over a hosted embedding API: it keeps the published numbers reproducible
and means a failed network connection cannot kill the viva demo.

### Build-time pipeline

```
data/corpus/*.md
    → ingest.py           section-aware chunking on '## ' headers
    → MiniLM embeddings    384 dimensions, unit-normalised, cached to disk
    → in-memory index  and/or  Postgres + pgvector
    → run_eval.py          Hit Rate@k, MRR@5, refusal AUC
```

### Query-time flow

```
question → embed → retrieve top 3 → compare top score to threshold 0.35
                                        │
                          above ────────┴──────── below
                            │                       │
                  answer with citations      decline to answer
```

The refusal happens before any language model is consulted, so it is a guarantee
rather than an instruction in a prompt. This is the project's strongest safety
property.

---

## 4. Components built

| Component | File | Lines | State |
|---|---|---|---|
| Section-aware chunker | `backend/ingest.py` | 122 | Working |
| Four retrievers | `backend/retrievers.py` | 223 | Working |
| Evaluation harness | `eval/run_eval.py` | 175 | Working |
| Gold question set | `eval/goldset.jsonl` | 48 questions | Needs growing to 80 |
| API and web server | `backend/api.py` | 171 | Working |
| User interface | `frontend/index.html` | 411 | Working |
| Postgres backend | `backend/db.py`, `db/schema.sql` | 321 | Written, optional |
| Setup and corpus linter | `verify_setup.py` | 312 | Working |
| Corpus | `data/corpus/*.md` | 7 docs, 35 chunks | **Unsourced placeholders** |

Approximately 1,200 lines of Python, 411 lines of interface, 1,550 lines of
documentation.

### The four retrievers, and why there are four

1. **Keyword overlap** — the original prototype's method: what fraction of the
   question's words appear in the passage. Kept deliberately unimproved as the
   baseline to beat. No term weighting, no length normalisation.
2. **BM25** — implemented from the formula rather than imported, so the parameter
   choices (`k1=1.5`, `b=0.75`) can be defended. Weights rare terms heavily,
   saturates on repetition, normalises for passage length.
3. **Dense** — sentence-transformers `all-MiniLM-L6-v2`, 384 dimensions,
   normalised so the dot product equals cosine similarity. Matches on meaning
   rather than shared vocabulary.
4. **Hybrid RRF** — reciprocal rank fusion of BM25 and dense. Fuses ranks rather
   than scores, so two incompatible scoring scales never need calibrating against
   each other.

---

## 5. Results to date

Corpus: 35 chunks from 7 documents. Gold set: 48 questions, 40 with a labelled
correct passage, 8 deliberately out of scope.

| Retriever | R@1 | R@3 | R@5 | MRR@5 | AUC |
|---|---|---|---|---|---|
| keyword_overlap | 0.450 | 0.650 | 0.800 | 0.573 | 0.839 |
| bm25 | 0.475 | 0.775 | 0.850 | 0.626 | 0.927 |
| dense | 0.925 | 1.000 | 1.000 | 0.963 | pending |
| hybrid_rrf | 0.725 | 0.925 | 0.950 | 0.823 | pending |

Dense and hybrid figures are from the 19 August run at 30 chunks; AUC was added
after that run and needs recomputing.

**Recall@3 by question type:**

| Retriever | emergency | in-corpus | paraphrase |
|---|---|---|---|
| keyword_overlap | 0.667 | 0.800 | 0.333 |
| bm25 | 0.667 | 0.880 | 0.583 |
| dense | 1.000 | 1.000 | 1.000 |
| hybrid_rrf | 1.000 | 0.960 | 0.833 |

### Findings

**Dense retrieval closes the paraphrase gap entirely**, 0.333 to 1.000. This is
the central predicted result and it held. Questions phrased in the user's own
words rather than the corpus's vocabulary are exactly where lexical matching
fails, and it is the realistic case for a consumer health assistant.

**Hybrid RRF underperforms dense alone**, 0.925 against 1.000 on Recall@3 and
0.823 against 0.963 on MRR. This contradicts the common assumption that hybrid is
always better. The mechanism is that RRF weights both retrievers equally while
BM25 is substantially weaker on this corpus, so fusion drags the stronger
retriever down. Reported as a finding, not a failure. Weighted RRF is a planned
ablation.

**Perfect scores indicate a saturated benchmark, not an excellent retriever.**
Recall@3 of 1.000 across 35 chunks means the model beat 34 distractors. These
numbers are expected to fall, and become informative, at 250 chunks.

**Adding corpus without adding gold questions makes the benchmark harder but not
better measured.** Adding one document moved the keyword baseline's paraphrase
recall from 0.417 to 0.333, purely from additional accidental token overlap.
Corpus and gold set must grow together.

### Two methodology corrections made during development

**The separation metric was replaced with AUC.** The original metric was the raw
gap between mean top-1 scores on answerable versus out-of-scope questions. It was
not comparable across retrievers: BM25 scores are unbounded, cosine sits in 0 to
1, RRF sits near 1/60. Replaced with the probability that an answerable question
outscores an out-of-scope one, which depends only on ordering.

**The served retriever was changed from hybrid to dense.** The API was returning
fusion results while checking them against a 0.35 threshold. Fusion scores sit
near 1/60, so the grounded flag was permanently false. A threshold is only
meaningful on the scale it was calibrated on.

---

## 6. Not built

| Component | Why deferred |
|---|---|
| Emergency symptom override | Must fire before retrieval; needs the corpus in place |
| Follow-up question rewriting | Known bug: "does it affect blood sugar" loses the topic |
| Language model answer generation | A generator over placeholder chunks hides retrieval bugs behind fluent prose |
| Threshold calibration | Requires a gold set large enough to sweep against |
| Groundedness and refusal-accuracy evaluation | Requires generation to exist first |

---

## 7. Scope changes requiring supervisor approval

Five items. The first four were identified from the approved deck; the fifth
follows from the project being solo rather than a four-person team.

1. **Remove photo-based symptom analysis.** An AI assessing a photograph of a
   lesion is performing diagnosis. No labelled clinical image dataset exists for
   this project, so accuracy and false-negative rate cannot be measured. Proposal:
   retain vision for expiry-label OCR only.

2. **Reframe the risk predictor.** An LLM emitting a numerical risk percentage is
   an unvalidated clinical prediction model. Proposal: implement the published
   Indian Diabetes Risk Score as a deterministic calculator and use the language
   model only to explain inputs and results in plain language. This yields a
   citable basis and a comparison table.

3. **Replace the evaluation metrics on slide 7.** The deck lists false positive
   and false negative rate, which require ground-truth classification labels this
   project does not have. Proposal: Hit Rate@k, MRR, refusal accuracy,
   groundedness rate, and latency. False positive and false negative are then
   defined on the refusal mechanism, where they are measurable.

4. **Remove the revenue-model claim from slide 13.** No market data supports it,
   and it draws attention away from the methodology.

5. **Reduce scope for a single developer.** The original plan assumed four people.
   Proposal: cut the risk calculator, expiry OCR, the vitals and yoga product
   tabs, and the Postgres requirement. Retain the corpus, the retrieval ablation,
   threshold calibration, the emergency override, the refusal gate, one
   generation provider, and the paper.

**A tightly scoped retrieval and refusal study with real measurements is more
defensible than a broad application with a thin corpus, and it is the version one
person can finish.**

---

## 8. Critical path

**Gate G2: 8 September.** Corpus at 250 chunks and gold set at 80 labelled
questions. Roughly 25 sourced documents, one per day.

Nothing else on the project matters until that exists. Every retrieval number is
a function of corpus size, and the current benchmark is too small to measure
anything.

Sources by licence:

- **MedlinePlus and NIH health topic pages** — US government, public domain. Note
  that the Medical Encyclopedia at `/ency/` is licensed from A.D.A.M. Inc. and is
  **not** public domain. The distinction matters.
- **CDC** — mostly public domain, verify per page.
- **WHO fact sheets** — CC BY-NC-SA 3.0 IGO, usable with attribution.
- **ICMR and MoHFW India** — required for India-specific screening thresholds.
- **WebMD, Healthline, Mayo Clinic, UpToDate** — proprietary, excluded.

Content must be paraphrased, not pasted. `verify_setup.py` fails the build on any
document lacking a real `source_url`.

### Schedule after G2

| Window | Work |
|---|---|
| 9 to 15 Sep | Full ablation on the real corpus, threshold calibration, latency |
| 16 to 29 Sep | Emergency override, refusal enforcement, query rewriting, generation |
| 30 Sep to 6 Oct | Refusal accuracy, groundedness evaluation, paper skeleton |
| 7 to 20 Oct | Interface polish, citation rendering, offline fallback |
| 27 Oct | **Scope freeze** |
| 28 Oct to 10 Nov | Paper and deck |
| 11 to 17 Nov | Rehearsal, including one full run with the network disconnected |

---

## 9. Deliberate exclusions

**Report upload with LLM interpretation.** Requested and declined. An LLM reading
a blood test and explaining what the values mean is diagnosis. More importantly it
breaks the project's central claim: an uploaded document is not in the corpus, so
any statement about its contents is ungrounded by construction and the refusal
threshold cannot protect against it.

A defensible alternative is specified for October if the schedule permits: extract
only test and condition **names** from an uploaded report, use those as retrieval
queries, and return corpus passages explaining what each test measures. Never
touch the values. Every output remains cited, refusal still functions, and it is
evaluable on two metrics: extraction accuracy and retrieval accuracy.

**Authentication and user accounts.** The system stores no identifiable health
data, which is a clean answer to a privacy question. To be stated as a scope
decision in the limitations section rather than left as an apparent oversight.

---

## 10. Limitations to state in the paper

- Corpus size limits generalisability
- No clinical validation and no clinician review of corpus content
- No user study
- English only
- Retrieval evaluated on a self-authored gold set, which carries author bias
- Perfect retrieval scores at small corpus size indicate benchmark saturation
- No authentication, no persistence, single-user

Stating these plainly scores better than omitting them, because a panel can see
the gaps regardless.

---

## 11. How to run it

```powershell
cd C:\dev\healthdesk
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
python verify_setup.py
```

Then open the folder in VS Code, trust it if prompted, select the `.venv`
interpreter, press **F5**, and choose **Run HealthDesk**. The browser opens on
http://localhost:8000.

Other F5 options: score the retrievers, score fast without the model download,
check the corpus, seed Postgres.

`Ctrl+Shift+P` then Tasks: Run Task adds **REGRESSION**, which clears the
embedding cache, checks the corpus, and re-scores in sequence. Run it before every
supervisor meeting so quoted numbers match the code.

---

## 12. Honest assessment

**Working:** a complete, measured retrieval system with a usable interface, an
evaluation harness producing real numbers, two documented methodology corrections,
and one genuine negative finding.

**The risk:** 20 days to Gate G2 with the corpus not started, solo, alongside
other coursework. The engineering is not the risk. The content is.

**If the corpus reaches only 180 chunks by 8 September**, the fallback is to cut
the generation layer entirely and submit a retrieval-only study. That remains a
complete final-year project. A thin chatbot on a thin corpus is not.
