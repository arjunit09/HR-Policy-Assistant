import os
import chromadb
from sentence_transformers import SentenceTransformer

DB_PATH = os.getenv("CHROMA_DB_DIR", "chroma_db")
COLLECTION_NAME = "hr_policies"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

_model = None


def get_embedding_model():
    """Lazily load and cache the SentenceTransformer model once."""
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _model


def retrieve_relevant_chunks(question, top_k=5, source_filter=None):
    """Retrieve the top_k most relevant HR policy chunks, optionally filtered by source."""
    if not isinstance(question, str) or not question.strip():
        print("Warning: Please provide a valid non-empty question.")
        return []

    if source_filter is not None and (not isinstance(source_filter, str) or not source_filter.strip()):
        print("Warning: Invalid source_filter provided.")
        return []

    client = chromadb.PersistentClient(path=DB_PATH)
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    total_records = collection.count()
    if total_records == 0:
        print("Warning: The ChromaDB collection 'hr_policies' is empty. Run ingest.py first.")
        return []

    model = get_embedding_model()
    query_embedding = model.encode(question.strip()).tolist()
    n_results = min(top_k, total_records)

    query_kwargs = {
        "query_embeddings": [query_embedding],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    if source_filter:
        query_kwargs["where"] = {"source": source_filter.strip()}

    try:
        results = collection.query(**query_kwargs)
    except Exception as exc:
        print(f"Warning: Query failed: {exc}")
        return []

    ids = results.get("ids", [[]])[0]
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    retrieved_chunks = []
    for chunk_id, text, metadata, distance in zip(ids, documents, metadatas, distances):
        retrieved_chunks.append({
            "chunk_id": chunk_id,
            "text": text,
            "source": metadata.get("source", "Unknown"),
            "page": metadata.get("page", "Unknown"),
            "section": metadata.get("section", "General"),
            "distance": distance,
        })

    return retrieved_chunks


def test_source_filtering():
    """Demonstrate searching all documents vs. filtering by 01_Leave_Policy.pdf."""
    sample_question = "How many annual leaves do employees receive?"
    print("\n--- Quick Test: All Documents ---")
    all_results = retrieve_relevant_chunks(sample_question, top_k=3)
    print(f"Found {len(all_results)} chunk(s); sources: {[r['source'] for r in all_results]}")

    print("\n--- Quick Test: Filtered to 01_Leave_Policy.pdf ---")
    filtered_results = retrieve_relevant_chunks(
        sample_question, top_k=3, source_filter="01_Leave_Policy.pdf"
    )
    print(f"Found {len(filtered_results)} chunk(s); sources: {[r['source'] for r in filtered_results]}")


if __name__ == "__main__":
    print("HR POLICY ASSISTANT")
    test_source_filtering()

    while True:
        try:
            question = input("\nAsk your question: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nThank you for using HR Policy Assistant!")
            break

        if question.lower() in {"exit", "quit"}:
            print("Thank you for using HR Policy Assistant!")
            break

        if not question:
            print("Please enter a valid question.")
            continue

        print("\nSearching relevant policies...\n")

        try:
            chunks = retrieve_relevant_chunks(question, top_k=5)
        except Exception as exc:
            print(f"An error occurred while searching: {exc}")
            continue

        if not chunks:
            print("No matching policy chunks found.")
            continue

        for i, chunk in enumerate(chunks, start=1):
            print(f"[{i}] Source: {chunk['source']}")
            print(f"Page: {chunk['page']}")
            print(f"Section: {chunk['section']}")
            print(f"Distance: {chunk['distance']:.4f}")
            print(f"Text: {chunk['text']}\n")
