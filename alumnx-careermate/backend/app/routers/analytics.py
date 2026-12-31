from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.services.analytics import get_dashboard_analytics
from app.services.feedback_management import submit_feedback as store_feedback
from app.services.authentication import AuthenticatedUser, get_authenticated_user, require_admin


router = APIRouter(prefix="/analytics", tags=["analytics"])


class FeedbackRequest(BaseModel):
    conversation_id: str | None = None
    rating: str = Field(pattern="^(happy|neutral|unhappy)$")
    comment: str | None = Field(default=None, max_length=2000)


@router.post("/feedback")
def submit_feedback(
    payload: FeedbackRequest,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    return store_feedback(user.id, payload.conversation_id, payload.rating, payload.comment)


@router.get("/dashboard")
def dashboard(user: AuthenticatedUser = Depends(require_admin)):
    return get_dashboard_analytics()
