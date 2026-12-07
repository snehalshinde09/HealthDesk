# Deck vs buildable reality

The deck is the contract you are graded against. Right now it promises more than
four students can build in one semester, and two of its promises are ones you
should not want to keep. This document is the reconciliation, slide by slide.

Read the "verdict" column first. Everything marked CUT or REFRAME needs a
conversation with Prof. Sood and Prof. Bhadane before Phase 3 work starts, not
after.

---

## Slide 6, Research objectives

| Promise | Verdict | Why |
|---|---|---|
| Disease tracking, health checks, fitness plans, expiry tracking in one app | KEEP, downgrade | These are CRUD screens. They already exist in `HealthDesk_App.jsx`. Present them as the product shell, not as research contribution. |
| Use AI to catch health risks early | REFRAME | See Risk Predictor below. As written this is a clinical prediction claim. |
| Use AI to scan photos for expiry labels | KEEP, optional | OCR on a printed date is a bounded, verifiable task. Low risk, easy to demo. Ship it last. |
| Use AI to scan photos for symptom checks | **CUT** | See below. This is the single biggest liability in the deck. |
| Secure and scalable architecture | KEEP, downgrade | "Scales" is not demonstrable in a semester. Say "designed to scale" and show the architecture diagram. Do not claim autoscaling you never load-tested. |

### Why symptom photo analysis must go

An LLM looking at a photo of a mole, a rash, or an eye and returning an assessment
is performing diagnosis. Three problems, in order of how badly they hurt you:

1. **Ethics review.** A panel that takes medical AI seriously will ask what your
   safeguard is against a false negative on a photo of a melanoma. There is no
   good answer. "We added a disclaimer" is not one.
2. **You cannot evaluate it.** Measuring diagnostic accuracy needs a labelled
   clinical image dataset with confirmed outcomes. You do not have one and cannot
   get one.
3. **It is not novel.** Vision models doing symptom triage is a crowded, published
   area with documented failure rates. You would be reimplementing a known-weak
   thing without the data to characterise it.

Replacing it costs you nothing: expiry-label OCR keeps the "Scan & Analyze" feature
name and the vision capability on the deck, without the clinical claim.

### Why Risk Predictor needs reframing

An LLM emitting "your diabetes risk is 34%" is an unvalidated clinical prediction
model. Validated risk scores exist and are published (FINDRISC and the Indian
Diabetes Risk Score are the obvious ones for your population). Two honest options:

- **Preferred:** implement a published, citable risk score as a deterministic
  calculator. Then use the LLM only to *explain* the inputs and the result in plain
  language. Now your risk numbers are defensible because someone else validated
  them, and you have a real citation.
- **Acceptable:** keep the LLM but present output as a qualitative flag
  ("several risk factors present, discuss screening with a doctor"), never a number,
  and say explicitly in the deck that it is not a validated risk model.

Option one is more work and much stronger. It also gives you a genuine comparison:
LLM-generated risk assessment versus the published instrument, on the same inputs.
That is a results table.

---

## Slide 7, Research methodology and evaluation metrics

This slide has the most damaging error in the deck. It lists:

- Response accuracy
- False positive rate
- False negative rate
- User task completion rate

False positive and false negative rate require ground-truth labels from a
classification task. You have no labelled clinical dataset, so as written these
numbers cannot be produced. **If this slide survives to the final presentation,
you will be asked for those numbers and you will not have them.**

Replace with metrics you can actually compute, all of which the eval harness
already produces or will:

| Metric | What it measures | Where it comes from |
|---|---|---|
| Hit Rate@k (k = 1, 3, 5) | Does retrieval surface the correct source | `eval/run_eval.py` |
| MRR@5 | Does it rank the correct source first | `eval/run_eval.py` |
| Score separation | Is a refusal threshold possible at all | `eval/run_eval.py` |
| Refusal accuracy | Correct refusals on out-of-scope questions, and false refusals on answerable ones | Phase 4 |
| Groundedness rate | Fraction of answer claims traceable to a retrieved chunk | Phase 4, manual + LLM-as-judge |
| Median end-to-end latency | Retrieval + generation, on the demo machine | Phase 4 |

Note that "false positive" and "false negative" do have a legitimate home here:
a false refusal of an answerable question is a false positive for the guard, and
an answered out-of-scope question is a false negative. Define them that way, on
the guardrail rather than on a phantom disease classifier, and the slide becomes
honest and measurable.

"Response accuracy" is too vague to defend. Split it into groundedness and
retrieval accuracy above.

---

## Slide 8, Software requirements

Deck says React Native and FastAPI microservices. The code says Next.js web app
and no Python service. Delivery target agreed is web plus paper, no mobile app.

Fix the slide to match: Next.js (React) web front end, Node API routes, Postgres
with pgvector for retrieval, Python for the offline evaluation harness. Drop
React Native, drop microservices, drop Redis unless something actually caches.

Keep Docker only if you actually containerise. An examiner who sees Docker on a
slide may ask to see the Dockerfile.

---

## Slide 9, Hardware requirements

Deck says managed Kubernetes or ECS, autoscaled behind a load balancer. You are
not going to deploy that, and nobody expects you to.

Say: deployed on a single managed host (Vercel or a small VPS) with the vector
store in managed Postgres; the architecture separates retrieval from generation so
either can be scaled independently. That is a real architectural property you can
point at in a diagram. Autoscaling you never configured is not.

---

## Slide 10, Expected outcomes

"Four functioning AI features on live model calls" is fine if the four are:
Health Assistant (grounded RAG chat), Risk Explainer (published score plus LLM
explanation), Expiry OCR, and Plan Generation. That list is buildable.

Add one outcome the current deck is missing, and make it the headline:

> A measured comparison of retrieval strategies showing that hybrid retrieval with
> a calibrated refusal threshold reduces ungrounded answers relative to a keyword
> baseline.

That sentence is the only thing on the slide that is a *research* outcome rather
than a feature list. **[Likely]** it is also what moves the grade.

---

## Slide 13, Conclusion

Remove "five-stream revenue model" and "viable, scalable health-tech product."

Reason: it invites a business-viability critique you have no data for, on a slide
where you want the panel thinking about your methodology. It also undercuts the
research framing. If your supervisor specifically wants the commercial angle, put
it in a single clearly-labelled future-work bullet and move on.

---

## Slide 14, References

Currently empty. This is the cheapest grade you will ever pick up and it is
currently sitting at zero. You need, minimum:

- The BM25 source (Robertson and Zaragoza, the "Probabilistic Relevance Framework")
- The RRF source (Cormack, Clarke and Buettcher, 2009)
- The RAG paper (Lewis et al., 2020)
- The sentence-embedding paper (Reimers and Gurevych, Sentence-BERT, 2019)
- Every corpus source you actually use, with URL and access date
- The published risk score you implement, if you take that route
- Two or three papers on LLM hallucination or groundedness in clinical settings,
  for the literature review

Your literature review slide currently compares consumer apps (MyFitnessPal,
HealthifyMe). That is market analysis, not a literature survey. A panel in a
Computer Science department expects papers. Keep the app comparison, add the papers.

---

## The research gap claim needs sharpening

Slide 5 currently argues the gap is *combination*: no single app unifies disease
management, risk prediction, fitness AI, and expiry tracking for Indian users.

That is a product-integration gap, not a research gap, and it is weak because the
obvious answer is "because nobody wants one app that does those four unrelated
things." Feature-union arguments are hard to defend.

A defensible version is already sitting in your own slide 5, in the sentence about
competitors treating AI safety as an afterthought. Lead with that instead:

> Consumer health assistants built on LLMs generally cannot demonstrate that their
> answers are grounded in verified sources, and they cannot demonstrate when they
> correctly decline to answer. The gap is measurement: refusal behaviour is
> asserted in marketing copy rather than evaluated. This work builds and measures
> it on an India-specific corpus.

Narrower, harder to attack, and it matches what you are actually building.

---

## Team split, four people

Rough division that keeps everyone on the critical path and gives each person
something to own in the viva:

- **Corpus and gold set.** Source selection, licensing, front matter, the 100
  labelled questions. Least glamorous, highest impact on every number in the paper.
- **Retrieval and evaluation.** The Python harness, the ablation table, threshold
  calibration. This person answers the hardest viva questions.
- **Backend and guardrails.** The Next.js API route, emergency override, refusal
  logic, the risk-score calculator.
- **Frontend and documentation.** The app shell, citation display, the paper's
  figures, the deck rebuild.

Everyone should be able to explain the pipeline end to end regardless of what they
built. **[Likely]** panels ask a question to whoever looks least confident.
