
import json
import csv
from pathlib import Path

from app.services.retrieval.fusion import HybridRetriever


ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = ROOT / "evaluation" / "dataset" / "rag_eval_v1.jsonl"
MANIFEST_PATH = ROOT / "evaluation" / "dataset" / "source_manifest.json"
OUTPUT_DIR = ROOT / "evaluation" / "results"

COURSE_BY_SOURCE = {
    "sample_coa": "FOODREG",
    "coa_reference": "COA",
    "dbms_guide": "DBMS",
    "module2_lecture": "DBMS",
    "module3_lecture": "DBMS",
    "module4_lecture": "DBMS",
    "module6_lecture": "DBMS",
    "attention_is_all_you_need": "ML",
}

COURSES = ["COA", "DBMS", "FOODREG", "ML"]

TOP_K = 5
CANDIDATE_LIMIT = 20


def load_dataset():
    with DATASET_PATH.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def load_manifest():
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


def is_relevant(result, expected_source, relevant_pages):
    metadata = result.get("metadata", {})

    actual_source = metadata.get("source")
    actual_page = metadata.get("page")

    return (
        normalize_source(actual_source)
        == normalize_source(expected_source)
        and actual_page in relevant_pages
    )


def evaluate_answerable(retriever, record, source_names):
    source_id = record["source_id"]
    course_code = COURSE_BY_SOURCE[source_id]
    expected_source = source_names[source_id]
    relevant_pages = set(record["relevant_pages"])

    results = retriever.search(
        query=record["question"],
        course_code=course_code,
        top_k=TOP_K,
        candidate_limit=CANDIDATE_LIMIT,
    )

    relevant_ranks = [
        rank
        for rank, result in enumerate(results, start=1)
        if is_relevant(result, expected_source, relevant_pages)
    ]

    retrieved_pages = {
        result["metadata"].get("page")
        for result in results
        if is_relevant(result, expected_source, relevant_pages)
    }

    return {
        "id": record["id"],
        "question": record["question"],
        "source_id": source_id,
        "course_code": course_code,
        "expected_source": expected_source,
        "relevant_pages": sorted(relevant_pages),
        "retrieved_count": len(results),
        "relevant_ranks": relevant_ranks,
        "hit_at_1": int(any(rank <= 1 for rank in relevant_ranks)),
        "hit_at_3": int(any(rank <= 3 for rank in relevant_ranks)),
        "hit_at_5": int(any(rank <= 5 for rank in relevant_ranks)),
        "page_recall_at_5": (
            len(retrieved_pages) / len(relevant_pages)
            if relevant_pages else 0.0
        ),
        "mrr_at_5": (
            1.0 / relevant_ranks[0]
            if relevant_ranks else 0.0
        ),
    }


def evaluate_unanswerable(retriever, record):
    results_by_course = {}

    for course_code in COURSES:
        results = retriever.search(
            query=record["question"],
            course_code=course_code,
            top_k=TOP_K,
            candidate_limit=CANDIDATE_LIMIT,
        )

        results_by_course[course_code] = len(results)

    total_results = sum(results_by_course.values())

    return {
        "id": record["id"],
        "question": record["question"],
        "retrieved_count": total_results,
        "courses_with_results": sum(
            count > 0 for count in results_by_course.values()
        ),
        "results_by_course": json.dumps(results_by_course),
    }


def mean(rows, field):
    if not rows:
        return 0.0

    return sum(row[field] for row in rows) / len(rows)


def write_csv(path, rows):
    if not rows:
        return

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys()),
        )
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    records = load_dataset()
    source_names = load_manifest()

    answerable_records = [
        record for record in records if record["answerable"]
    ]

    unanswerable_records = [
        record for record in records if not record["answerable"]
    ]

    print(f"Total questions: {len(records)}")
    print(f"Answerable: {len(answerable_records)}")
    print(f"Unanswerable: {len(unanswerable_records)}")

    retriever = HybridRetriever()

    answerable_results = []

    for index, record in enumerate(answerable_records, start=1):
        print(
            f"\rAnswerable evaluation: {index}/{len(answerable_records)}",
            end="",
            flush=True,
        )

        answerable_results.append(
            evaluate_answerable(
                retriever,
                record,
                source_names,
            )
        )

    print("\n")

    unanswerable_results = []

    for index, record in enumerate(unanswerable_records, start=1):
        print(
            f"\rUnanswerable evaluation: {index}/{len(unanswerable_records)}",
            end="",
            flush=True,
        )

        unanswerable_results.append(
            evaluate_unanswerable(
                retriever,
                record,
            )
        )

    print("\n")

    metrics = {
        "total_questions": len(records),
        "answerable_questions": len(answerable_results),
        "unanswerable_questions": len(unanswerable_results),
        "hit_rate_at_1": mean(answerable_results, "hit_at_1"),
        "hit_rate_at_3": mean(answerable_results, "hit_at_3"),
        "hit_rate_at_5": mean(answerable_results, "hit_at_5"),
        "page_recall_at_5": mean(answerable_results, "page_recall_at_5"),
        "mrr_at_5": mean(answerable_results, "mrr_at_5"),
        "unanswerable_retrieval_rate": (
            sum(row["retrieved_count"] > 0 for row in unanswerable_results)
            / len(unanswerable_results)
            if unanswerable_results else 0.0
        ),
        "average_unanswerable_results": (
            mean(unanswerable_results, "retrieved_count")
            if unanswerable_results else 0.0
        ),
    }

    write_csv(
        OUTPUT_DIR / "answerable_results.csv",
        answerable_results,
    )

    write_csv(
        OUTPUT_DIR / "unanswerable_results.csv",
        unanswerable_results,
    )

    with (OUTPUT_DIR / "metrics.json").open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(metrics, file, indent=4)

    print("===== RETRIEVAL EVALUATION BASELINE =====")

    for metric, value in metrics.items():
        if isinstance(value, float):
            print(f"{metric}: {value:.4f}")
        else:
            print(f"{metric}: {value}")

    print(f"\nResults saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
