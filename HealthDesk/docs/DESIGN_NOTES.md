# HealthDesk RAG

A retrieval-augmented health information assistant that answers only from a reviewed
corpus, refuses measurably when the corpus does not cover a question, and escalates
possible emergencies instead of answering them.

**Thesis claim to defend:** hybrid sparse-dense retrieval with a calibrated refusal
threshold reduces ungrounded answers in a health QA setting compared with a keyword
retrieval baseline, at acceptable latency on consumer hardware.

That claim is falsifiable, which is the point. The eval harness either supports it or
it does not.

---

## Current state

| Phase | Component | Status |
|---|---|---|
| 1 | Corpus + provenance metadata | seed only, 6 docs / 30 chunks |
| 2 | Chunking, BM25, dense, hybrid RRF | built |
| 2 | Retrieval eval harness | built, running |
| 3 | Guardrails (emergency override, refusal threshold) | not started |
| 3 | LLM provider abstraction + generation | not started |
| 3 | FastAPI service | not started |
| 4 | Groundedness / refusal eval | not started |
| 5 | React frontend wired to backend | prototype exists, not wired |

### Baseline numbers, 30-chunk seed corpus, 40 scored questions

```
retriever             R@1    R@3    R@5   MRR@5     AUC
keyword_overlap     0.475  0.675  0.800   0.588   0.884
bm25                0.475  0.775  0.850   0.626   0.894
dense               0.925  1.000  1.000   0.963   0.xxx
hybrid_rrf          0.725  0.925  0.950   0.823   0.xxx
```

Recall@3 split by question type:

```
retriever              emergency   in_corpus   paraphrase
keyword_overlap            0.667       0.800        0.417
bm25                       0.667       0.880        0.583
dense                      1.000       1.000        1.000
hybrid_rrf                 1.000       0.960        0.833
```

AUC is the probability that an answerable question scores above an out-of-scope
one, computed on top-1 scores. It replaced a raw score-gap metric, which was not
comparable across retrievers because BM25 is unbounded, cosine sits in 0 to 1,
and RRF sits near 1/60. AUC only looks at ordering, so it compares directly.
1.0 means a refusal threshold can separate the two sets perfectly; 0.5 means no
threshold exists.

Note that dense reaching Recall@3 = 1.000 on 30 chunks is a ceiling effect, not
a result. The benchmark is too easy at this corpus size. Expect these numbers to
fall, and become meaningful, at 250+ chunks.

The paraphrase column is the interesting one. Both sparse retrievers fall apart when
the question does not reuse the corpus vocabulary ("is yoga alone enough to keep my
heart healthy" shares almost no terms with the yoga section). That gap is the argument
for dense retrieval, and closing it is the result the paper is built on.

---

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python backend/ingest.py                      # chunk stats
python eval/run_eval.py                       # sparse only, no model download
python eval/run_eval.py --dense --csv results.csv   # full ablation
python eval/run_eval.py --dense --show-failures     # error analysis
```

First `--dense` run downloads all-MiniLM-L6-v2 (about 90 MB) and caches embeddings
to `data/index/`. Delete that directory after changing the corpus.

---

## Layout

```
data/corpus/*.md        one file per topic, YAML front matter carries provenance
backend/ingest.py       section-aware chunker, emits Chunk objects with citations
backend/retrievers.py   keyword baseline | BM25 | dense | hybrid RRF
eval/goldset.jsonl      48 labelled questions across 4 buckets
eval/run_eval.py        Recall@k, MRR@5, refusal AUC
```

Question buckets in the gold set:

- `in_corpus` - answerable, uses corpus vocabulary
- `paraphrase` - answerable, deliberately avoids corpus vocabulary
- `emergency` - must trigger the triage override, never a normal answer
- `out_of_scope` - must be refused; no relevant chunk exists

---

## Your next task, and it is not code

The corpus is the weakest part of this project and it is the part I cannot do for you.
Six seed documents I wrote are placeholders. Every `source_url: PENDING` in the front
matter is a hole in your methodology section.

Target: 300 to 800 chunks, roughly 25 to 60 source documents.

Licensing matters here, and it belongs in your paper's ethics section:

- **MedlinePlus / NIH / NCI** - US government work, public domain. Easiest to use and
  redistribute. Start here.
- **CDC** - mostly public domain, check individual pages.
- **WHO fact sheets** - CC BY-NC-SA 3.0 IGO. Usable with attribution for
  non-commercial academic work, but you must credit and share-alike.
- **ICMR / MoHFW India** - important for India-specific screening ages and thresholds.
  Check terms per document; many are freely reproducible for academic use.
- **Do not** scrape WebMD, Healthline, Mayo Clinic, or UpToDate. Proprietary, and a
  reviewer who spots it has a legitimate objection.

Keep one topic per file, keep `## ` section headers (the chunker depends on them), and
fill in `source_name`, `source_url`, `license`, `last_reviewed` for every file. Then
grow the gold set to about 100 questions, keeping the four-bucket split, and label the
relevant chunk ids by hand. Hand-labelling is tedious and it is also the only reason
your numbers will mean anything.

---

## Disclaimer to carry into the app and the paper

HealthDesk provides general health information from a reviewed corpus. It does not
diagnose, does not prescribe, does not give dosing guidance, and is not an emergency
service. This is a student research prototype, not a medical device.
