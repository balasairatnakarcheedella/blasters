import os
import uuid

from fastapi import HTTPException

from app.database import get_connection
from app.services.gemini_integration import generate_grounded_answer
from app.services.knowledge_retrieval import (
    append_source_citations,
    format_grounded_answer,
    retrieve_context,
)
from app.services.token_tracking import estimate_gemini_cost, record_operation


def get_conversation_history(conversation_id: str, limit: int = 12) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT role, content FROM messages WHERE conversation_id = ? "
            "ORDER BY id DESC LIMIT ?",
            (conversation_id, limit),
        ).fetchall()
    return list(reversed([dict(row) for row in rows]))


def send_chat_message(message: str, user_id: str, conversation_id: str | None = None) -> dict:
    conversation_id = conversation_id or str(uuid.uuid4())
    with get_connection() as connection:
        existing = connection.execute(
            "SELECT user_id FROM conversations WHERE id = ?",
            (conversation_id,),
        ).fetchone()
        if existing and existing["user_id"] != user_id:
            raise HTTPException(status_code=404, detail="Conversation not found")
        connection.execute(
            "INSERT OR IGNORE INTO conversations (id, user_id, title) VALUES (?, ?, ?)",
            (conversation_id, user_id, message[:80]),
        )
        connection.execute(
            "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (conversation_id,),
        )
        connection.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
            (conversation_id, message),
        )

    context_documents = retrieve_context(message)
    history = get_conversation_history(conversation_id)
    gemini_response = (
        generate_grounded_answer(message, context_documents, history)
        if context_documents
        else None
    )

    if gemini_response:
        answer = gemini_response.answer
        input_tokens = gemini_response.input_tokens
        output_tokens = gemini_response.output_tokens
        source = "alumnx-knowledge-base + gemini"
        model = gemini_response.model
        usage_source = gemini_response.usage_source
        cost_status = "estimated"
        estimated_cost = estimate_gemini_cost(input_tokens, output_tokens)
    else:
        answer = format_grounded_answer(context_documents)
        input_tokens = 0
        output_tokens = 0
        source = "alumnx-knowledge-base" if context_documents else "knowledge-base-no-match"
        model = None
        usage_source = "not_applicable"
        cost_status = "not_applicable"
        estimated_cost = 0.0

    answer = append_source_citations(answer, context_documents)

    with get_connection() as connection:
        connection.execute(
            "INSERT INTO messages (conversation_id, role, content, source, input_tokens, "
            "output_tokens, estimated_cost_usd) VALUES (?, 'assistant', ?, ?, ?, ?, ?)",
            (conversation_id, answer, source, input_tokens, output_tokens, estimated_cost),
        )
        record_operation(
            connection,
            operation_name="knowledge_chat",
            conversation_id=conversation_id,
            model=model or (os.getenv("GEMINI_MODEL", "gemini-2.0-flash") if gemini_response else None),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost_usd=estimated_cost,
            usage_source=usage_source,
            cost_status=cost_status,
        )

    return {
        "answer": answer,
        "conversation_id": conversation_id,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "estimated_cost_usd": estimated_cost,
        "source": source,
        "usage_source": usage_source,
    }
