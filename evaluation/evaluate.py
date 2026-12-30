import json
import sys
from pathlib import Path

# Allow importing generate.py from the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from generate import generate_answer  # noqa: E402

TEST_QUESTIONS_PATH = Path(__file__).resolve().parent / "test_questions.json"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"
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


def evaluate():
    """Run all evaluation questions and save results to evaluation/results.json."""
    test_cases = load_test_questions(TEST_QUESTIONS_PATH)
    if not test_cases:
        return

    results = []
    correct_refusals = 0
    incorrect_refusals = 0
    answered_questions = 0
    failed_tests = 0
    passed_tests = 0

    for case in test_cases:
        q_id = case.get("id")
        question = case.get("question", "")
        expected_answer = case.get("expected_answer", "")
        expected_source = case.get("expected_source")
        expected_behavior = case.get("expected_behavior", "answer")

        try:
            generated_answer = generate_answer(question)
        except Exception as exc:
            generated_answer = f"Error: {exc}"

        is_refusal = REFUSAL_PHRASE.lower() in generated_answer.lower()
        is_api_error = generated_answer.startswith("Error")

        if expected_behavior == "refuse":
            if is_refusal and not is_api_error:
                status = "PASS"
                correct_refusals += 1
                passed_tests += 1
            else:
                status = "FAIL"
                failed_tests += 1
        else:
            if is_api_error:
                status = "FAIL (API/Config Error)"
                failed_tests += 1
            elif is_refusal:
                status = "FAIL (Incorrect Refusal)"
                incorrect_refusals += 1
                failed_tests += 1
            else:
                # An answer was generated; factual accuracy must be verified manually
                status = "PASS (Requires Manual Verification)"
                answered_questions += 1
                passed_tests += 1

        print(f"=== Question {q_id} ===")
        print(f"Question:          {question}")
        print(f"Expected Behavior: {expected_behavior}")
        print(f"Status:            {status}")
        print(f"Generated Answer:  {generated_answer}")
        if expected_behavior == "answer":
            print(f"Expected Answer:   {expected_answer}")
            print(f"Expected Source:   {expected_source}")
        print()

        results.append({
            "id": q_id,
            "question": question,
            "expected_behavior": expected_behavior,
            "expected_source": expected_source,
            "expected_answer": expected_answer,
            "generated_answer": generated_answer,
            "status": status,
        })

    total_questions = len(test_cases)
    pass_percentage = (passed_tests / total_questions * 100) if total_questions else 0.0

    summary = {
        "total_questions": total_questions,
        "correct_refusals": correct_refusals,
        "incorrect_refusals": incorrect_refusals,
        "answered_questions": answered_questions,
        "failed_tests": failed_tests,
        "pass_percentage": round(pass_percentage, 2),
    }

    print("=== EVALUATION SUMMARY ===")
    print(f"Total questions:          {summary['total_questions']}")
    print(f"Correct refusals:         {summary['correct_refusals']}")
    print(f"Incorrect refusals:       {summary['incorrect_refusals']}")
    print(f"Answered questions:       {summary['answered_questions']} (verify manually)")
    print(f"Failed tests:             {summary['failed_tests']}")
    print(f"Overall pass percentage:  {summary['pass_percentage']:.2f}%")

    output_data = {
        "summary": summary,
        "results": results,
    }
    with open(RESULTS_PATH, "w", encoding="utf-8") as file:
        json.dump(output_data, file, indent=2, ensure_ascii=False)

    print(f"\nResults saved to '{RESULTS_PATH}'.")


if __name__ == "__main__":
    evaluate()
