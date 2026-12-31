import re
from collections import Counter

from app.database import get_connection


def get_dashboard_analytics() -> dict:
    with get_connection() as connection:
        conversation_count = connection.execute(
            "SELECT COUNT(*) AS total FROM conversations"
        ).fetchone()["total"]
        user_count = connection.execute(
            "SELECT COUNT(*) AS total FROM users"
        ).fetchone()["total"]
        questions = [
            row["content"].strip()
            for row in connection.execute(
                "SELECT content FROM messages WHERE role = 'user'"
            ).fetchall()
        ]
        common_questions = Counter(
            re.sub(r"\s+", " ", question.lower()).rstrip("?.!")
            for question in questions
        )
        feedback_rows = connection.execute(
            "SELECT rating, human_comment, ai_sentiment, ai_sentiment_reason, created_at "
            "FROM feedback"
        ).fetchall()
        human_counts = Counter(row["rating"] for row in feedback_rows)
        ai_counts = Counter(row["ai_sentiment"] for row in feedback_rows)
        token_row = connection.execute(
            "SELECT COALESCE(SUM(input_tokens), 0) AS input_tokens, "
            "COALESCE(SUM(output_tokens), 0) AS output_tokens, "
            "COALESCE(SUM(estimated_cost_usd), 0) AS estimated_cost_usd FROM ai_usage"
        ).fetchone()
        conversation_usage = connection.execute(
            "SELECT conversation_id, SUM(input_tokens) AS input_tokens, "
            "SUM(output_tokens) AS output_tokens, SUM(estimated_cost_usd) AS estimated_cost_usd "
            "FROM ai_usage WHERE conversation_id IS NOT NULL "
            "GROUP BY conversation_id ORDER BY conversation_id"
        ).fetchall()
        operation_usage = connection.execute(
            "SELECT operation_name, conversation_id, model, SUM(input_tokens) AS input_tokens, "
            "SUM(output_tokens) AS output_tokens, SUM(estimated_cost_usd) AS estimated_cost_usd, "
            "usage_source, cost_status, COUNT(*) AS operation_count "
            "FROM ai_usage GROUP BY operation_name, conversation_id, model, usage_source, cost_status"
        ).fetchall()

    feedback_items = [dict(row) for row in feedback_rows]
    return {
        "total_conversations": conversation_count,
        "total_users": user_count,
        "most_common_questions": [
            {"question": question, "count": count}
            for question, count in common_questions.most_common(5)
        ],
        "human_feedback": {
            "happy": human_counts["happy"],
            "neutral": human_counts["neutral"],
            "unhappy": human_counts["unhappy"],
            "satisfaction": round(
                human_counts["happy"] / sum(human_counts.values()) * 100, 1
            ) if human_counts else 0,
            "items": feedback_items,
        },
        "ai_evaluated_sentiment": {
            "happy": ai_counts["happy"],
            "neutral": ai_counts["neutral"],
            "unhappy": ai_counts["unhappy"],
        },
        "tokens": {
            "input": token_row["input_tokens"],
            "output": token_row["output_tokens"],
            "total": token_row["input_tokens"] + token_row["output_tokens"],
            "estimated_cost_usd": round(token_row["estimated_cost_usd"], 8),
            "cost_label": "estimated",
        },
        "conversation_usage": [dict(row) for row in conversation_usage],
        "operation_usage": [dict(row) for row in operation_usage],
    }
