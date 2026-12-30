import json
import sys
from pathlib import Path

# Allow importing retrieve.py from the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from retrieve import retrieve_relevant_chunks  # noqa: E402

TEST_QUESTIONS_PATH = Path(__file__).resolve().parent / "test_questions.json"
OUTPUT_PATH = Path(__file__).resolve().parent / "retrieval_comparison.json"


def load_test_questions(path):
    """Load evaluation test cases from JSON."""
    if not path.exists():
        print(f"Error: Test questions file not found at '{path}'.")
        return None
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError as exc:
        print(f"Error: Invalid JSON in '{path}': {exc}")
        return None


def run_retrieval_experiment(test_cases, top_k):
    """Run retrieval for all questions with a given top_k and compute source accuracy."""
    records = []
    answerable_count = 0
    hits = 0

    for case in test_cases:
        q_id = case.get("id")
        question = case.get("question", "")
        expected_source = case.get("expected_source")
        expected_behavior = case.get("expected_behavior", "answer")

        chunks = retrieve_relevant_chunks(question, top_k=top_k)
        retrieved_sources = [c.get("source") for c in chunks]
        retrieved_pages = [c.get("page") for c in chunks]
        retrieved_chunk_ids = [c.get("chunk_id") for c in chunks]
        distances = [c.get("distance") for c in chunks]

        source_hit = None
        if expected_behavior == "answer" and expected_source:
            answerable_count += 1
            source_hit = expected_source in retrieved_sources
            if source_hit:
                hits += 1

        records.append({
            "id": q_id,
            "question": question,
            "expected_behavior": expected_behavior,
            "expected_source": expected_source,
            "retrieved_sources": retrieved_sources,
            "retrieved_pages": retrieved_pages,
            "retrieved_chunk_ids": retrieved_chunk_ids,
            "distances": distances,
            "source_hit": source_hit,
        })

    accuracy = (hits / answerable_count * 100) if answerable_count else 0.0
    summary = {
        "top_k": top_k,
        "total_questions": len(test_cases),
        "answerable_questions": answerable_count,
        "expected_source_hits": hits,
        "source_accuracy_percent": round(accuracy, 2),
    }
    return summary, records


def main():
    test_cases = load_test_questions(TEST_QUESTIONS_PATH)
    if not test_cases:
        return

    print("Running Experiment A (top_k=3)...")
    summary_k3, records_k3 = run_retrieval_experiment(test_cases, top_k=3)

    print("Running Experiment B (top_k=5)...")
    summary_k5, records_k5 = run_retrieval_experiment(test_cases, top_k=5)

    # Print comparison table
    print("\n=== RETRIEVAL COMPARISON (top_k=3 vs top_k=5) ===")
    print(f"{'Metric':<30} | {'top_k=3':<12} | {'top_k=5':<12}")
    print("-" * 60)
    print(f"{'Total Questions':<30} | {summary_k3['total_questions']:<12} | {summary_k5['total_questions']:<12}")
    print(f"{'Answerable Questions':<30} | {summary_k3['answerable_questions']:<12} | {summary_k5['answerable_questions']:<12}")
    print(f"{'Expected Source Hits':<30} | {summary_k3['expected_source_hits']:<12} | {summary_k5['expected_source_hits']:<12}")
    print(f"{'Source Accuracy (%)':<30} | {summary_k3['source_accuracy_percent']:<12} | {summary_k5['source_accuracy_percent']:<12}")

    output_data = {
        "experiment_a_top_3": {
            "summary": summary_k3,
            "results": records_k3,
        },
        "experiment_b_top_5": {
            "summary": summary_k5,
            "results": records_k5,
        },
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(output_data, file, indent=2, ensure_ascii=False)

    print(f"\nComplete results saved to '{OUTPUT_PATH}'.")


if __name__ == "__main__":
    main()
