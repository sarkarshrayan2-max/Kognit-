"""Phase 2, Experiment 1: Candidate pool size ablation (isolated from production code).

Evaluates HybridRetriever.search() with candidate_limit in [20, 40, 60] while
holding all other parameters constant:
- same 20 target queries (S01-S10, R01-R10)
- same ground-truth labels
- same models, RRF (rrf_k=60), reranker, and final rank fusion
- same top_k=20

Usage:
    python -m evaluation.exp1_candidate_pool
"""

import json
from pathlib import Path
from typing import Dict, List

from app.services.retrieval.fusion import HybridRetriever


ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = ROOT / "evaluation" / "dataset" / "rag_eval_v1.jsonl"
MANIFEST_PATH = ROOT / "evaluation" / "dataset" / "source_manifest.json"
OUTPUT_PATH = ROOT / "evaluation" / "results" / "exp1_candidate_pool.json"

TARGET_IDS = {f"S{i:02d}" for i in range(1, 11)} | {f"R{i:02d}" for i in range(1, 11)}

COURSE_BY_SOURCE = {
    "sample_coa": "FOODREG",
    "module3_lecture": "DBMS",
}

CANDIDATE_LIMITS = [20, 40, 60]
TOP_K = 20
RRF_K = 60


def load_records() -> List[Dict]:
    with DATASET_PATH.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def load_source_names() -> Dict[str, str]:
    with MANIFEST_PATH.open(encoding="utf-8") as file:
        manifest = json.load(file)
    return {
        doc["source_id"]: Path(doc["path"]).name
        for doc in manifest["documents"]
    }


def normalize_source(source: str) -> str:
    if not source:
        return ""
    filename = Path(source).name
    if "_" in filename:
        prefix, remainder = filename.split("_", 1)
        if len(prefix) == 16 and all(c in "0123456789abcdefABCDEF" for c in prefix):
            return remainder
    return filename


def compute_metrics(rows: List[Dict]) -> Dict:
    total = len(rows)
    if total == 0:
        return {}
    hit1 = sum(r["hit1"] for r in rows)
    hit3 = sum(r["hit3"] for r in rows)
    hit5 = sum(r["hit5"] for r in rows)
    hit10 = sum(r["hit10"] for r in rows)
    mrr = sum(r["reciprocal_rank"] for r in rows) / total
    ranks = [r["first_relevant_rank"] for r in rows if r["first_relevant_rank"] is not None]
    avg_rank = sum(ranks) / len(ranks) if ranks else 0.0
    return {
        "queries": total,
        "hit1": hit1,
        "hit1_rate": round(hit1 / total, 4),
        "hit3": hit3,
        "hit3_rate": round(hit3 / total, 4),
        "hit5": hit5,
        "hit5_rate": round(hit5 / total, 4),
        "hit10": hit10,
        "hit10_rate": round(hit10 / total, 4),
        "mrr": round(mrr, 4),
        "avg_first_relevant_rank": round(avg_rank, 2),
    }


def evaluate_limit(retriever: HybridRetriever, targets: List[Dict], source_names: Dict[str, str], candidate_limit: int) -> Dict:
    rows = []
    for record in targets:
        query = record["question"]
        course_code = COURSE_BY_SOURCE[record["source_id"]]
        expected_source = normalize_source(source_names[record["source_id"]])
        relevant_pages = set(record["relevant_pages"])

        results = retriever.search(
            query=query,
            course_code=course_code,
            top_k=TOP_K,
            candidate_limit=candidate_limit,
            rrf_k=RRF_K,
        )

        relevant_ranks = []
        rerank_only_ranks = []
        for rank, item in enumerate(results, start=1):
            payload = item["metadata"]
            is_rel = (
                normalize_source(payload.get("source")) == expected_source
                and payload.get("page") in relevant_pages
            )
            if is_rel:
                relevant_ranks.append(rank)
                rerank_only_ranks.append(payload.get("rerank_rank"))

        first_rank = min(relevant_ranks) if relevant_ranks else None
        first_rerank_rank = min(rerank_only_ranks) if rerank_only_ranks else None

        rows.append({
            "id": record["id"],
            "first_relevant_rank": first_rank,
            "best_rerank_rank": first_rerank_rank,
            "hit1": first_rank is not None and first_rank <= 1,
            "hit3": first_rank is not None and first_rank <= 3,
            "hit5": first_rank is not None and first_rank <= 5,
            "hit10": first_rank is not None and first_rank <= 10,
            "reciprocal_rank": 1.0 / first_rank if first_rank else 0.0,
        })

    s_rows = [r for r in rows if r["id"].startswith("S")]
    r_rows = [r for r in rows if r["id"].startswith("R")]

    return {
        "candidate_limit": candidate_limit,
        "overall": compute_metrics(rows),
        "s_series": compute_metrics(s_rows),
        "r_series": compute_metrics(r_rows),
        "per_query": {r["id"]: r["first_relevant_rank"] for r in rows},
        "per_query_best_rerank_rank": {r["id"]: r["best_rerank_rank"] for r in rows},
    }


def main():
    records = load_records()
    source_names = load_source_names()
    targets = [r for r in records if r["id"] in TARGET_IDS]
    targets.sort(key=lambda r: r["id"])

    retriever = HybridRetriever()
    all_runs = []

    for limit in CANDIDATE_LIMITS:
        print(f"\nRunning candidate_limit={limit}...")
        run = evaluate_limit(retriever, targets, source_names, limit)
        all_runs.append(run)
        ov = run["overall"]
        print(
            f"  Overall | Hit@1: {ov['hit1']}/{ov['queries']} ({ov['hit1_rate']:.2%}) "
            f"| Hit@3: {ov['hit3_rate']:.2%} | Hit@5: {ov['hit5_rate']:.2%} "
            f"| Hit@10: {ov['hit10_rate']:.2%} | MRR: {ov['mrr']:.4f} "
            f"| AvgRank: {ov['avg_first_relevant_rank']:.2f}"
        )

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(all_runs, file, indent=2)

    print("\n" + "=" * 78)
    print("COMPARISON TABLE (Overall, n=20, top_k=20, rrf_k=60)")
    print("=" * 78)
    print(f"{'Limit':>6} | {'Hit@1':>12} | {'Hit@3':>8} | {'Hit@5':>8} | {'Hit@10':>8} | {'MRR':>8} | {'AvgRank':>8}")
    print("-" * 78)
    for run in all_runs:
        ov = run["overall"]
        print(
            f"{run['candidate_limit']:>6} | "
            f"{ov['hit1']:>2}/{ov['queries']} ({ov['hit1_rate']:>5.1%}) | "
            f"{ov['hit3_rate']:>7.1%} | "
            f"{ov['hit5_rate']:>7.1%} | "
            f"{ov['hit10_rate']:>7.1%} | "
            f"{ov['mrr']:>8.4f} | "
            f"{ov['avg_first_relevant_rank']:>8.2f}"
        )

    baseline_map = all_runs[0]["per_query"]
    print("\nPer-query rank shifts vs candidate_limit=20:")
    any_shift = False
    for run in all_runs[1:]:
        shifts = [
            f"{qid}: {baseline_map[qid]} -> {rank}"
            for qid, rank in run["per_query"].items()
            if rank != baseline_map[qid]
        ]
        print(f"  limit={run['candidate_limit']}: " + (", ".join(shifts) if shifts else "no changes"))
        if shifts:
            any_shift = True
    if not any_shift:
        print("  (Identical final rankings across all candidate limits)")

    print(f"\nSaved full results to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
