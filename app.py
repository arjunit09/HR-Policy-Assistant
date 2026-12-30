import json
import os
import uuid
from pathlib import Path
import chromadb
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request, session, stream_with_context
from pypdf import PdfReader
from feedback_db import get_feedback_for_conversation, init_feedback_db, save_feedback
from generate import generate_answer_with_sources, stream_answer_with_sources
from ingest import ensure_indexed

load_dotenv()
init_feedback_db()
ensure_indexed()

app = Flask(__name__)
# Use a secret key from .env for signing session cookies, with a dev fallback
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-in-production")

DOCUMENTS_DIR = Path("documents")
CHROMA_DB_DIR = os.getenv("CHROMA_DB_DIR", "chroma_db")
COLLECTION_NAME = "hr_policies"


def get_conversation_id():
    """Return the current session's conversation_id, creating one if needed."""
    if "conversation_id" not in session:
        session["conversation_id"] = uuid.uuid4().hex
    return session["conversation_id"]


def get_documents_status():
    """Inspect documents/ and ChromaDB to build real-time indexing statistics."""
    chunk_counts = {}
    try:
        client = chromadb.PersistentClient(path=CHROMA_DB_DIR)
        collection = client.get_or_create_collection(name=COLLECTION_NAME)
        if collection.count() > 0:
            records = collection.get(include=["metadatas"])
            for meta in records.get("metadatas") or []:
                src = (meta or {}).get("source")
                if src:
                    chunk_counts[src] = chunk_counts.get(src, 0) + 1
    except Exception:
        chunk_counts = {}

    documents = []
    total_pages = 0
    total_chunks = 0

    if DOCUMENTS_DIR.exists():
        for pdf_path in sorted(DOCUMENTS_DIR.glob("*.pdf")):
            pages = 0
            try:
                pages = len(PdfReader(pdf_path).pages)
            except Exception:
                pages = 0

            chunks = chunk_counts.get(pdf_path.name, 0)
            status = "Indexed" if chunks > 0 else "Not Indexed"

            total_pages += pages
            total_chunks += chunks
            documents.append({
                "filename": pdf_path.name,
                "pages": pages,
                "chunks": chunks,
                "status": status,
            })

    return {
        "documents": documents,
        "total_docs": len(documents),
        "total_pages": total_pages,
        "total_chunks": total_chunks,
    }


@app.route("/")
def home():
    """Render the main HR Policy Assistant chat page with saved session history and feedback."""
    conv_id = get_conversation_id()
    chat_history = session.get("chat_history", [])
    feedback_map = get_feedback_for_conversation(conv_id)
    return render_template(
        "index.html",
        chat_history=chat_history,
        feedback_map=feedback_map,
    )


@app.route("/documents")
def documents_page():
    """Render the Document Management page with live PDF and ChromaDB statistics."""
    stats = get_documents_status()
    return render_template("documents.html", stats=stats)


@app.route("/ask", methods=["POST"])
def ask():
    """Accept a user question via POST, run RAG generation, and save to session."""
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()

    if not question:
        return jsonify({"error": "Please enter a valid HR policy question."}), 400

    try:
        get_conversation_id()
        history = session.get("chat_history", [])
        result = generate_answer_with_sources(question, chat_history=history)
        answer = result["answer"]
        sources = result["sources"]

        # Save both user question and assistant answer (with sources) in the session
        history.append({"role": "user", "text": question})
        assistant_index = len(history)
        history.append({"role": "assistant", "text": answer, "sources": sources})
        session["chat_history"] = history
        session.modified = True

        return jsonify({
            "answer": answer,
            "sources": sources,
            "message_index": assistant_index,
        })
    except Exception:
        return jsonify({"error": "Something went wrong while generating the answer. Please try again."}), 500


@app.route("/ask_stream", methods=["POST"])
def ask_stream():
    """Stream RAG-generated answer chunks as NDJSON using stream_with_context."""
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()

    if not question:
        return jsonify({"error": "Please enter a valid HR policy question."}), 400

    conv_id = get_conversation_id()
    history = list(session.get("chat_history", []))

    def generate_stream():
        for event in stream_answer_with_sources(question, chat_history=history):
            if event["type"] == "done":
                history.append({"role": "user", "text": question})
                assistant_index = len(history)
                history.append({
                    "role": "assistant",
                    "text": event["answer"],
                    "sources": event["sources"],
                })
                session["chat_history"] = history
                session["conversation_id"] = conv_id
                session.modified = True
                event["message_index"] = assistant_index
            yield json.dumps(event) + "\n"

    return Response(stream_with_context(generate_stream()), mimetype="application/x-ndjson")


@app.route("/feedback", methods=["POST"])
def submit_feedback():
    """Save or update user feedback (thumbs up/down + optional comment) in SQLite."""
    data = request.get_json(silent=True) or {}
    rating = data.get("rating")
    message_index = data.get("message_index")
    question = (data.get("question") or "").strip()
    answer = (data.get("answer") or "").strip()
    comment = (data.get("comment") or "").strip()[:500]

    if rating not in ("up", "down"):
        return jsonify({"error": "Rating must be 'up' or 'down'."}), 400
    if not isinstance(message_index, int) or message_index < 0:
        return jsonify({"error": "Invalid message index."}), 400
    if not question or not answer:
        return jsonify({"error": "Question and answer are required."}), 400

    try:
        conv_id = get_conversation_id()
        save_feedback(conv_id, message_index, question, answer, rating, comment)
        return jsonify({"status": "saved", "rating": rating})
    except Exception:
        return jsonify({"error": "Could not save feedback."}), 500


@app.route("/clear", methods=["POST"])
def clear_chat():
    """Clear the current user's chat history and reset conversation_id."""
    session.pop("chat_history", None)
    session["conversation_id"] = uuid.uuid4().hex
    return jsonify({"status": "cleared"})


if __name__ == "__main__":
    app.run(debug=True)
