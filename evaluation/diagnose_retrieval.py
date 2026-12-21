import json
from pathlib import Path

from app.services.retrieval.fusion import HybridRetriever


ROOT = Path(__file__).resolve().parents[1]

DATASET_PATH = ROOT / "evaluation" / "dataset" / "rag_eval_v1.jsonl"
MANIFEST_PATH = ROOT / "evaluation" / "dataset" / "source_manifest.json"

TARGET_IDS = {f"S{i:02d}" for i in range(1, 11)} | {f"R{i:02d}" for i in range(1, 11)}

COURSE_BY_SOURCE = {
    "sample_coa": "FOODREG",
    "module3_lecture": "DBMS",
}

CANDIDATE_LIMIT = 20
RRF_K = 60


def load_records():
    with DATASET_PATH.open(encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]


def load_source_names():
    with MANIFEST_PATH.open(encoding="utf-8") as file:
        manifest = json.load(file)

    return {
        document["source_id"]: Path(document["path"]).name
        for document in manifest["documents"]
    }


def normalize_source(source):
    if not source:
        return ""

    filename = Path(source).name

    if "_" in filename:
        prefix, remainder = filename.split("_", 1)

        if len(prefix) == 16 and all(
            character in "0123456789abcdefABCDEF"
            for character in prefix
        ):
            return remainder

    return filename


def chunk_key(payload, point_id):
    return HybridRetriever._chunk_key(payload, point_id)


def inspect_query(retriever, record, source_names):
    query = record["question"]
    course_code = COURSE_BY_SOURCE[record["source_id"]]

    expected_source = normalize_source(
        source_names[record["source_id"]]
    )

    relevant_pages = set(record["relevant_pages"])

    results = retriever.search(
        query=query,
        course_code=course_code,
        top_k=20,
        candidate_limit=20,
    )

    reranked = []

    for item in results:
        payload = item["metadata"]

        actual_source = normalize_source(
            payload.get("source")
        )

        actual_page = payload.get("page")

        is_relevant = (
            actual_source == expected_source
            and actual_page in relevant_pages
        )

        reranked.append({
            "payload": payload,
            "text": item["text"],
            "score": item["score"],
            "retrieval_rank": payload.get("retrieval_rank"),
            "rerank_rank": payload.get("rerank_rank"),
            "rerank_score": payload.get("rerank_score"),
            "relevant": is_relevant,
        })

    print("\n" + "=" * 90)
    print(f"QUESTION: {record['id']}")
    print(query)
    print(f"Course: {course_code}")
    print(f"Expected source: {expected_source}")
    print(f"Relevant pages: {sorted(relevant_pages)}")
    print("=" * 90)

    print("\nPRODUCTION FINAL TOP 20")

    for rank, item in enumerate(reranked, start=1):
        payload = item["payload"]

        marker = "  <-- RELEVANT" if item["relevant"] else ""

        print(
            f"Rank {rank:2} | "
            f"Final {item['score']:.6f} | "
            f"Retrieval Rank {item['retrieval_rank']} | "
            f"Rerank Rank {item['rerank_rank']} | "
            f"Rerank Score {item['rerank_score']:.6f} | "
            f"Page {payload.get('page')} | "
            f"Chunk {payload.get('chunk_index')}"
            f"{marker}"
        )

        if rank <= 5 or item["relevant"]:
            preview = item["text"].replace("\n", " ")
            print(f"    TEXT: {preview[:700]}")

    relevant_ranks = [
        rank
        for rank, item in enumerate(reranked, start=1)
        if item["relevant"]
    ]

    first_relevant_rank = min(relevant_ranks) if relevant_ranks else None

    return {
        "id": record["id"],
        "first_relevant_rank": first_relevant_rank,
        "hit1": first_relevant_rank is not None and first_relevant_rank <= 1,
        "hit3": first_relevant_rank is not None and first_relevant_rank <= 3,
        "hit5": first_relevant_rank is not None and first_relevant_rank <= 5,
        "hit10": first_relevant_rank is not None and first_relevant_rank <= 10,
        "reciprocal_rank": 1 / first_relevant_rank if first_relevant_rank else 0,
    }


def print_summary(results, title):
    total = len(results)
    if total == 0:
        return

    hit1 = sum(item["hit1"] for item in results)
    hit3 = sum(item["hit3"] for item in results)
    hit5 = sum(item["hit5"] for item in results)
    hit10 = sum(item["hit10"] for item in results)

    mrr = sum(item["reciprocal_rank"] for item in results) / total

    successful_ranks = [
        item["first_relevant_rank"]
        for item in results
        if item["first_relevant_rank"] is not None
    ]

    avg_rank = (
        sum(successful_ranks) / len(successful_ranks)
        if successful_ranks else 0
    )

    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)
    print(f"Queries: {total}")
    print(f"Hit@1:  {hit1}/{total} ({hit1 / total:.2%})")
    print(f"Hit@3:  {hit3}/{total} ({hit3 / total:.2%})")
    print(f"Hit@5:  {hit5}/{total} ({hit5 / total:.2%})")
    print(f"Hit@10: {hit10}/{total} ({hit10 / total:.2%})")
    print(f"MRR:    {mrr:.4f}")
    print(f"Average first relevant rank (successful queries): {avg_rank:.2f}")

    print("\nPer-query results:")
    for item in results:
        rank = item["first_relevant_rank"]
        print(f"{item['id']}: Best relevant rank = {rank}")


def main():
    records = load_records()
    source_names = load_source_names()

    targets = [
        record
        for record in records
        if record["id"] in TARGET_IDS
    ]

    retriever = HybridRetriever()

    all_results = []

    for record in targets:
        result = inspect_query(retriever, record, source_names)
        all_results.append(result)

    s_results = [
        item for item in all_results
        if item["id"].startswith("S")
    ]

    r_results = [
        item for item in all_results
        if item["id"].startswith("R")
    ]

    print_summary(all_results, "OVERALL RETRIEVAL METRICS")
    print_summary(s_results, "S-SERIES METRICS")
    print_summary(r_results, "R-SERIES METRICS")


if __name__ == "__main__":
    main()
