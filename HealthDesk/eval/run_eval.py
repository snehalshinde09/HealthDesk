"""
Retrieval evaluation. Produces the ablation table for the results chapter.

Metrics:
  Recall@k  - fraction of questions where at least one labelled-relevant chunk
              appears in the top k. For single-answer questions this equals
              Hit Rate@k, which is the honest name for it; say so in the paper.
  MRR@5     - mean reciprocal rank of the first relevant chunk. Rewards putting
              the right chunk first, not just somewhere in the window.

Out-of-scope questions have no relevant chunk, so they are excluded from
retrieval metrics and scored separately by max-similarity separation: a good
retriever should score in-corpus questions clearly higher than out-of-scope
ones, which is what makes a refusal threshold possible at all.

Usage:
    python eval/run_eval.py                 # sparse only, no extra deps
    python eval/run_eval.py --dense         # adds dense + hybrid
    python eval/run_eval.py --dense --csv results.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from ingest import load_chunks          # noqa: E402
from retrievers import build_all        # noqa: E402

GOLD = Path(__file__).resolve().parent / "goldset.jsonl"
KS = (1, 3, 5)


def load_gold() -> list[dict]:
    with GOLD.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def is_relevant(chunk_id: str, relevant: list[str]) -> bool:
    return any(chunk_id.startswith(r) for r in relevant)


def discriminability(in_corpus: list[float], out_of_scope: list[float]) -> float:
    """Probability that a randomly chosen answerable question scores higher than a
    randomly chosen out-of-scope one. This is ROC AUC, computed on top-1 scores.

    Why not the raw score gap: BM25 scores are unbounded, cosine sits in roughly
    0 to 1, and RRF sits near 1/60. A raw difference is meaningless across those
    scales. AUC only looks at ordering, so it is directly comparable between
    retrievers.

    1.0 = the threshold can separate the two sets perfectly.
    0.5 = no threshold exists; refusal is impossible.
    """
    if not in_corpus or not out_of_scope:
        return float("nan")
    wins = ties = 0
    for a in in_corpus:
        for b in out_of_scope:
            if a > b:
                wins += 1
            elif a == b:
                ties += 1
    return (wins + 0.5 * ties) / (len(in_corpus) * len(out_of_scope))


def evaluate(retriever, gold: list[dict], max_k: int = 5) -> dict:
    scored = [g for g in gold if g["relevant"]]
    oos = [g for g in gold if not g["relevant"]]

    recall = {k: 0 for k in KS}
    rr: list[float] = []
    per_bucket: dict[str, list[int]] = {}
    top_scores_in: list[float] = []
    top_scores_oos: list[float] = []
    failures: list[tuple[str, str, str]] = []

    for g in scored:
        hits = retriever.search(g["query"], k=max_k)
        ids = [h.chunk.chunk_id for h in hits]
        first = next(
            (i + 1 for i, cid in enumerate(ids) if is_relevant(cid, g["relevant"])), None
        )
        for k in KS:
            if first and first <= k:
                recall[k] += 1
        rr.append(1.0 / first if first else 0.0)
        per_bucket.setdefault(g["bucket"], []).append(1 if first and first <= 3 else 0)
        if hits:
            top_scores_in.append(hits[0].score)
        if not first or first > 3:
            failures.append((g["qid"], g["query"], ids[0] if ids else "NO_HITS"))

    for g in oos:
        hits = retriever.search(g["query"], k=1)
        top_scores_oos.append(hits[0].score if hits else 0.0)

    n = len(scored)
    return {
        "retriever": retriever.name,
        "n": n,
        **{f"recall@{k}": recall[k] / n for k in KS},
        "mrr@5": statistics.mean(rr),
        "bucket_recall@3": {b: sum(v) / len(v) for b, v in per_bucket.items()},
        "auc": discriminability(top_scores_in, top_scores_oos),
        "mean_top_score_in_corpus": statistics.mean(top_scores_in) if top_scores_in else 0,
        "mean_top_score_out_of_scope": statistics.mean(top_scores_oos) if top_scores_oos else 0,
        "failures": failures,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dense", action="store_true", help="include dense + hybrid")
    ap.add_argument("--csv", type=str, default=None)
    ap.add_argument("--show-failures", action="store_true")
    args = ap.parse_args()

    chunks = load_chunks()
    gold = load_gold()
    retrievers = build_all(chunks, include_dense=args.dense)

    print(f"corpus: {len(chunks)} chunks | goldset: {len(gold)} questions "
          f"({sum(1 for g in gold if g['relevant'])} scored, "
          f"{sum(1 for g in gold if not g['relevant'])} out-of-scope)\n")

    header = f"{'retriever':<18}{'R@1':>7}{'R@3':>7}{'R@5':>7}{'MRR@5':>8}{'AUC':>8}"
    print(header)
    print("-" * len(header))

    rows = []
    for r in retrievers.values():
        m = evaluate(r, gold)
        print(f"{m['retriever']:<18}{m['recall@1']:>7.3f}{m['recall@3']:>7.3f}"
              f"{m['recall@5']:>7.3f}{m['mrr@5']:>8.3f}{m['auc']:>8.3f}")
        rows.append(m)

    print("\nAUC = P(answerable scores above out-of-scope). 1.0 separable, 0.5 impossible.")

    print("\nRecall@3 by question type")
    buckets = sorted({b for m in rows for b in m["bucket_recall@3"]})
    print(f"{'retriever':<18}" + "".join(f"{b:>14}" for b in buckets))
    for m in rows:
        print(f"{m['retriever']:<18}" +
              "".join(f"{m['bucket_recall@3'].get(b, float('nan')):>14.3f}" for b in buckets))

    if args.show_failures:
        for m in rows:
            print(f"\nmisses ({m['retriever']}):")
            for qid, q, got in m["failures"]:
                print(f"  {qid}  {q[:58]:<60} -> {got}")

    if args.csv:
        out = Path(args.csv)
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["retriever", "n", *[f"recall@{k}" for k in KS], "mrr@5",
                        "auc", "mean_top_in", "mean_top_oos"])
            for m in rows:
                w.writerow([m["retriever"], m["n"], *[f"{m[f'recall@{k}']:.4f}" for k in KS],
                            f"{m['mrr@5']:.4f}", f"{m['auc']:.4f}",
                            f"{m['mean_top_score_in_corpus']:.4f}",
                            f"{m['mean_top_score_out_of_scope']:.4f}"])
        print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
