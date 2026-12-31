from fastapi import HTTPException

from app.database import get_connection
from app.services.sentiment_analysis import evaluate_sentiment


def submit_feedback(
    user_id: str,
    conversation_id: str | None,
    rating: str,
    comment: str | None,
) -> dict:
    sentiment, reason = evaluate_sentiment(comment)
    with get_connection() as connection:
        if conversation_id:
            owner = connection.execute(
                "SELECT 1 FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            ).fetchone()
            if not owner:
                raise HTTPException(status_code=404, detail="Conversation not found")
        connection.execute(
            "INSERT INTO feedback (conversation_id, user_id, rating, human_comment, "
            "ai_sentiment, ai_sentiment_reason) VALUES (?, ?, ?, ?, ?, ?)",
            (conversation_id, user_id, rating, comment, sentiment, reason),
        )
    return {
        "stored": True,
        "human_rating": rating,
        "ai_sentiment": sentiment,
        "ai_sentiment_reason": reason,
    }
