from uuid import uuid4
from fastapi import APIRouter, HTTPException
from app.schemas import ChatRequest, ChatResponse
from app.services.retrieval import retrieve
from app.services.gemini import answer
from app.services.citations import citation_from_chunk
from app.services.db import connect

router = APIRouter()

@router.post("/api/chat", response_model=ChatResponse)
def chat(body: ChatRequest):
    conversation_id = body.conversation_id or str(uuid4())
    with connect() as db:
        history = [dict(r) for r in db.execute(
            "SELECT role,content FROM chat_history WHERE conversation_id=? ORDER BY rowid DESC LIMIT 12",
            (conversation_id,)).fetchall()][::-1]
    chunks = retrieve(body.message, limit=8, chapter=body.chapter)
    try:
        response, cited = answer(body.message, history, chunks)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    with connect() as db:
        db.executemany("INSERT INTO chat_history(conversation_id,role,content) VALUES(?,?,?)",
                       [(conversation_id, "user", body.message), (conversation_id, "assistant", response)])
    return {"answer": response, "conversation_id": conversation_id, "sources": [citation_from_chunk(c) for c in cited]}
