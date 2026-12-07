# Plan: 12 August to end of November

Working backward from submission. Adjust the dates if your exact date differs,
but keep the **gates** and the **scope freeze** where they are relative to it.

Assumed submission: **Friday 20 November 2026**.

**Revised 19 August:** one week was lost to inactivity. G1 is overdue and G2's
target is reduced rather than its date moved. See `START_HERE.md` for the
reasoning.

The single most important thing on this page: **the corpus deadline is
8 September, not November.** Every retrieval number in your paper is a function
of corpus size. Miss that date and the results chapter compresses into the weeks
you need for writing.

---

## The gates

Five checkpoints. Each one is a yes/no question with an objective answer. If a
gate fails, you take the fallback listed for it rather than pushing the date.

| # | Date | Gate | Fallback if failed |
|---|---|---|---|
| G1 | ~~18 Aug~~ **Fri 22 Aug** | All four machines run the stack; scope changes signed off by supervisors | Do not start corpus work until the deck changes are approved |
| G2 | Tue 8 Sep | Corpus at **250** chunks, gold set at **80** questions, `verify_setup.py` zero failures | Under 180 chunks: cut generation entirely, submit a retrieval-only study |
| G3 | Mon 6 Oct | Results table v2 complete: retrieval ablation, threshold calibration, refusal accuracy, groundedness | Drop the risk calculator and the OCR feature |
| G4 | Mon 27 Oct | **Scope freeze.** Nothing new after this date | No fallback. This is the fallback. |
| G5 | Fri 13 Nov | Full rehearsal with paper printed and demo run twice on the demo machine | Submit what exists; do not add anything in the final week |

Remaining gold-set questions (80 to 100) get labelled during week 5 while the
ablations run.

---

## Week by week

### Week 1, 12 to 18 Aug — setup and scope

- All four of you: dev container open, `verify_setup.py` LAYOUT and DEPS all
  PASS, `eval/run_eval.py` producing the baseline table. **[Certain]** do not let
  anyone skip this and "catch up later"; a teammate who cannot run the code
  cannot review it either.
- Take `DECK_RECONCILIATION.md` to Prof. Sood and Prof. Bhadane. Get explicit
  approval for: cutting symptom-photo analysis, replacing the false
  positive/negative metrics, reframing the risk predictor around a published
  instrument, dropping the revenue-model slide.
- Assign owners. Two people on corpus, one on retrieval and evaluation, one on
  backend and guardrails. The frontend is mostly built already.
- Agree a git branch convention and make one person responsible for merges.

**Gate G1.**

### Weeks 2 to 4, 19 Aug to 8 Sep — the corpus

This is the bottleneck and it is three full weeks. Do not let anything else
occupy this window.

- Source selection first, then writing. MedlinePlus and NIH are public domain and
  the easiest starting point; WHO fact sheets need attribution under
  CC BY-NC-SA; ICMR and MoHFW matter for your India-specific claims. WebMD,
  Healthline, Mayo and UpToDate are off limits.
- Target 25 to 60 documents producing 300 to 800 chunks. Paraphrase, never paste.
- Fill every front matter field. `source_url: PENDING` is a failure in
  `verify_setup.py` for a reason.
- In parall, grow `eval/goldset.jsonl` from 48 to 100 questions, keeping the four
  buckets: `in_corpus`, `paraphrase`, `emergency`, `out_of_scope`. Label the
  relevant chunk ids by hand. Tedious, and the only reason the numbers mean
  anything.
- Weekly quota, tracked visibly: roughly 8 documents and 18 gold questions per
  person-pair per week.

**Gate G2.** If the corpus is under 200 chunks on 8 September, stop and take the
fallback: a retrieval-only study with no generation layer is a complete,
defensible final-year project. A half-built chatbot on a thin corpus is not.

### Week 5, 9 to 15 Sep — first real results

- Run the full ablation on the real corpus: keyword baseline, BM25, dense,
  hybrid RRF. `results.csv` becomes Table 1.
- Calibrate `SIMILARITY_THRESHOLD` against the out-of-scope bucket instead of
  guessing. Sweep it, plot refusal accuracy against false-refusal rate, pick the
  value, and write down why. That plot is a figure.
- Seed Postgres, run `--parity`, measure query latency with and without the
  vector index. Report both.
- Optional ablations, each one a table row and each one cheap: stemming on/off,
  `embed_text` with and without the title prefix, BM25 `b` and `k1` variations,
  chunk size 150 versus 220 versus 320 words.

### Weeks 6 and 7, 16 to 29 Sep — guardrails and generation

- Emergency override, firing **before** retrieval so a chest-pain message never
  competes for similarity with a BMI paragraph.
- Refusal enforcement in `/chat`, using the calibrated threshold.
- Query rewriting for follow-ups. This fixes the real bug where "does it affect
  blood sugar" loses the PCOS topic entirely.
- Generation behind a provider interface: Gemini free tier as primary, Ollama
  with a local model as the offline fallback. **[Certain]** get Ollama working
  before November; lab wifi failing during a viva is a normal event, not an edge
  case.
- Citation rendering in the UI, using the real `source_url` from the corpus.

### Week 8, 30 Sep to 6 Oct — the evaluation that carries the grade

- Refusal accuracy: correct refusals on out-of-scope questions, false refusals on
  answerable ones. Define false positive and false negative on the **guard**,
  which is the honest home for those terms.
- Groundedness: for a sample of answers, is every claim traceable to a retrieved
  chunk. Manual annotation on 40 answers, cross-checked with an LLM-as-judge
  pass. Report both and report the disagreement rate.
- End-to-end latency, median and 95th percentile, on the machine you will demo on.
- Write the paper skeleton now: section headings, table captions, figure
  placeholders. Writing into a skeleton in November is achievable; writing from
  nothing is not.

**Gate G3.**

### Weeks 9 and 10, 7 to 20 Oct — product surface

Only what the deck promises and only what you can defend.

- Risk explainer: implement the published Indian Diabetes Risk Score as a
  deterministic calculator, then use the LLM only to explain the inputs and
  result in plain language. Optionally compare LLM-generated assessment against
  the published instrument on the same inputs. That comparison is a table.
- Expiry OCR on printed dates. Bounded, verifiable, low risk.
- Merge `HealthDesk_App.jsx` as the shell: home, vitals, expiry, yoga tabs with
  the chat widget mounted inside. That code is finished; do not rewrite it.
- Persist vitals and expiry items to the tables already in `db/schema.sql`.

### Week 11, 21 to 27 Oct — hardening

- No new features. Bug fixing, error states, empty states, loading states.
- Offline dry run: unplug the network, confirm retrieval and Ollama generation
  both still work.
- Re-run the full regression task and freeze `results.csv`.

**Gate G4, scope freeze.**

### Weeks 12 and 13, 28 Oct to 10 Nov — writing

- Paper: introduction, literature review with actual papers, methodology, results,
  discussion including honest limitations, conclusion, references.
- Rebuild the deck against `DECK_RECONCILIATION.md`. Fill slide 14; it is
  currently empty and it is free marks.
- Figures: the ablation table, the threshold sweep plot, the architecture diagram,
  the per-bucket recall chart.
- Limitations section, written honestly: corpus size, no clinical validation, no
  user study, English only, no auth. **[Likely]** a candid limitations section
  scores better than a defensive one, because the panel can see the gaps anyway.

### Week 14, 11 to 17 Nov — rehearsal

- Full run-through twice, on the actual demo machine, with the network off once.
- Each person must be able to explain the whole pipeline, not just their part.
  Panels ask questions to whoever looks least confident.
- Prepare answers for: why no vector index, where the BM25 parameters came from,
  why RRF fuses ranks not scores, how the threshold was chosen, what the false
  refusal rate is, why symptom photo analysis was excluded.

**Gate G5.** Then submit.

---

## What will actually go wrong

**[Likely] The corpus slips.** It is unglamorous, it is not coding, and it has no
visible output until it is done. Countermeasure: a visible weekly quota and
`verify_setup.py` output pasted into your group chat every Friday.

**[Likely] Someone builds a feature that is not on this plan** because it seemed
cool. Countermeasure: the scope freeze date exists in writing, and G4 has no
fallback by design.

**[Guessing] Other coursework eats September.** You have other subjects and
possibly exams. The plan has roughly one week of slack in total, all of it in
week 14. If you lose more than that, the thing to cut is the product surface in
weeks 9 and 10, not the evaluation in week 8. The evaluation is what makes this a
project rather than a demo.

**[Certain] The demo will fail at least once in rehearsal.** That is what
rehearsal is for. Failing in front of the panel because you never rehearsed is a
different category of problem.
