import json
import sys
from pathlib import Path

# Allow importing retrieve.py and generate.py from the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from generate import generate_answer  # noqa: E402
from retrieve import retrieve_relevant_chunks  # noqa: E402

TEST_QUESTIONS_PATH = Path(__file__).resolve().parent / "test_questions.json"
METRICS_RESULTS_PATH = Path(__file__).resolve().parent / "metrics_results.json"
REFUSAL_PHRASE = "I couldn't find this information in the available HR policy documents."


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


def calculate_metrics():
    """Calculate retrieval (source-proxy) and refusal metrics."""
    test_cases = load_test_questions(TEST_QUESTIONS_PATH)
    if not test_cases:
        return

    answerable_results = []
    refusal_results = []

    hit_count = 0
    precision_scores = []
    correct_refusals = 0

    for case in test_cases:
        q_id = case.get("id")
        question = case.get("question", "")
        expected_source = case.get("expected_source")
        expected_behavior = case.get("expected_behavior", "answer")

        if expected_behavior == "answer":
            chunks = retrieve_relevant_chunks(question, top_k=5)
            retrieved_sources = [c.get("source") for c in chunks]

            # Source-document matching is a proxy for relevance, not human-verified chunk relevance
            is_hit = bool(expected_source and expected_source in retrieved_sources)
            matching_chunks = sum(1 for src in retrieved_sources if src == expected_source)
            precision_at_5 = matching_chunks / 5.0

            if is_hit:
                hit_count += 1
            precision_scores.append(precision_at_5)

            answerable_results.append({
                "id": q_id,
                "question": question,
                "expected_source": expected_source,
                "retrieved_sources": retrieved_sources,
                "hit": is_hit,
                "precision_at_5_source_proxy": round(precision_at_5, 4),
            })

        elif expected_behavior == "refuse":
            try:
                answer = generate_answer(question)
            except Exception as exc:
                answer = f"Error: {exc}"

            is_api_error = answer.startswith("Error")
            is_refusal = (REFUSAL_PHRASE.lower() in answer.lower()) and not is_api_error
            if is_refusal:
                correct_refusals += 1

            refusal_results.append({
                "id": q_id,
                "question": question,
                "generated_answer": answer,
                "correct_refusal": is_refusal,
            })

    num_answerable = len(answerable_results)
    num_unsupported = len(refusal_results)

    hit_rate_percent = (hit_count / num_answerable * 100) if num_answerable else 0.0
    avg_precision_at_5 = (sum(precision_scores) / num_answerable) if num_answerable else 0.0
    refusal_accuracy_percent = (correct_refusals / num_unsupported * 100) if num_unsupported else 0.0

    summary = {
        "answerable_questions": num_answerable,
        "expected_source_hits": hit_count,
        "hit_rate_percent": round(hit_rate_percent, 2),
        "average_precision_at_5_source_proxy": round(avg_precision_at_5, 4),
        "unsupported_questions": num_unsupported,
        "correct_refusals": correct_refusals,
        "refusal_accuracy_percent": round(refusal_accuracy_percent, 2),
        "note": (
            "Source-document matching is used as a proxy for relevance, not human-verified chunk relevance. "
            "These metrics do not measure factual answer correctness."
        ),
    }

    print("=== RAG EVALUATION METRICS ===")
    print(f"Answerable questions:                  {summary['answerable_questions']}")
    print(f"Expected source retrieved (hits):      {summary['expected_source_hits']}")
    print(f"Hit Rate (%):                          {summary['hit_rate_percent']:.2f}%")
    print(f"Average Precision@5 (source proxy):    {summary['average_precision_at_5_source_proxy']:.4f}")
    print(f"Unsupported questions:                 {summary['unsupported_questions']}")
    print(f"Correct refusals:                      {summary['correct_refusals']}")
    print(f"Refusal accuracy (%):                  {summary['refusal_accuracy_percent']:.2f}%")
    print(f"\nNote: {summary['note']}")

    output_data = {
        "summary": summary,
        "answerable_results": answerable_results,
        "refusal_results": refusal_results,
    }
    with open(METRICS_RESULTS_PATH, "w", encoding="utf-8") as file:
        json.dump(output_data, file, indent=2, ensure_ascii=False)

    print(f"\nMetrics saved to '{METRICS_RESULTS_PATH}'.")


if __name__ == "__main__":
    calculate_metrics()
