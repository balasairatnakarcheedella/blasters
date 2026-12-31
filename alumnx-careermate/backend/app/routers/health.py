from fastapi import APIRouter

from app.services.knowledge_retrieval import load_knowledge

router = APIRouter(tags=["health"])

@router.get("/health")
def health_check():
    documents = load_knowledge()
    return {
        "status": "ok",
        "service": "Alumnx AI CareerMate",
        "knowledge_base_documents": len(documents),
    }
