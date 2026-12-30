import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "feedback.db"


def init_feedback_db():
    """Create the SQLite feedback table if it does not already exist."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                message_index INTEGER NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                rating TEXT NOT NULL CHECK(rating IN ('up', 'down')),
                comment TEXT,
                timestamp TEXT NOT NULL,
                UNIQUE(conversation_id, message_index)
            )
            """
        )
        conn.commit()


def save_feedback(conversation_id, message_index, question, answer, rating, comment=""):
    """Insert or update feedback for a specific message in a conversation."""
    timestamp = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO feedback (conversation_id, message_index, question, answer, rating, comment, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(conversation_id, message_index) DO UPDATE SET
                rating = excluded.rating,
                comment = excluded.comment,
                timestamp = excluded.timestamp
            """,
            (conversation_id, message_index, question, answer, rating, comment, timestamp),
        )
        conn.commit()


def get_feedback_for_conversation(conversation_id):
    """Return a mapping of message_index -> {rating, comment} for a conversation."""
    if not conversation_id:
        return {}
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT message_index, rating, comment FROM feedback WHERE conversation_id = ?",
            (conversation_id,),
        ).fetchall()
    return {
        row["message_index"]: {"rating": row["rating"], "comment": row["comment"] or ""}
        for row in rows
    }
