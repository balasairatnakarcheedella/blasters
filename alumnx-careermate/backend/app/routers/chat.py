from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.database import get_connection
from app.services.chat_management import send_chat_message
from app.services.authentication import AuthenticatedUser, get_authenticated_user


router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    conversation_id: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    source: str
    usage_source: str


class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    source: str | None = None
    created_at: str


class ConversationResponse(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[MessageResponse]


@router.post("", response_model=ChatResponse)
def post_chat_message(
    payload: ChatRequest,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):

    return send_chat_message(payload.message, user.id, payload.conversation_id)


@router.get("/conversations", response_model=list[ConversationResponse])
def list_conversations(user: AuthenticatedUser = Depends(get_authenticated_user)):
    with get_connection() as connection:
        conversations = connection.execute(
            "SELECT id, title, created_at, updated_at FROM conversations "
            "WHERE user_id = ? ORDER BY updated_at DESC",
            (user.id,),
        ).fetchall()
        result = []
        for conversation in conversations:
            messages = connection.execute(
                "SELECT id, role, content, source, created_at FROM messages "
                "WHERE conversation_id = ? ORDER BY id",
                (conversation["id"],),
            ).fetchall()
            result.append({
                "id": conversation["id"],
                "title": conversation["title"],
                "created_at": conversation["created_at"],
                "updated_at": conversation["updated_at"],
                "messages": [dict(message) for message in messages],
            })
    return result


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
def get_conversation(
    conversation_id: str,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    with get_connection() as connection:
        conversation = connection.execute(
            "SELECT id, title, created_at, updated_at FROM conversations "
            "WHERE id = ? AND user_id = ?",
            (conversation_id, user.id),
        ).fetchone()
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        messages = connection.execute(
            "SELECT id, role, content, source, created_at FROM messages "
            "WHERE conversation_id = ? ORDER BY id",
            (conversation_id,),
        ).fetchall()
    return {
        "id": conversation["id"],
        "title": conversation["title"],
        "created_at": conversation["created_at"],
        "updated_at": conversation["updated_at"],
        "messages": [dict(message) for message in messages],
    }
