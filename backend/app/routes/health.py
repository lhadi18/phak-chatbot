from fastapi import APIRouter
from app.services.retrieval import collection
from app.config import settings

router = APIRouter()

@router.get("/api/health")
def health():
    try:
        count = collection().count()
    except Exception:
        count = 0
    return {"status": "ok", "indexed_chunks": count, "gemini_configured": bool(settings.gemini_api_key)}
