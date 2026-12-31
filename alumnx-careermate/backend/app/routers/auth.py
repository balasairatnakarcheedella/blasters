from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field


from app.services.authentication import (
    AuthenticatedUser,
    authenticate_account,
    create_account,
    get_authenticated_user,
)


router = APIRouter(prefix="/auth", tags=["authentication"])


class CredentialsRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)


class SignupRequest(CredentialsRequest):
    display_name: str | None = Field(default=None, max_length=100)


@router.post("/signup")
def signup(payload: SignupRequest):
    return create_account(payload.email, payload.password, payload.display_name)


@router.post("/login")
def login(payload: CredentialsRequest):
    return authenticate_account(payload.email, payload.password)


@router.get("/me")
def current_account(user: AuthenticatedUser = Depends(get_authenticated_user)):
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "display_name": user.display_name,
    }
