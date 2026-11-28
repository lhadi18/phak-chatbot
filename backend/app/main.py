import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import settings
from app.services.db import init_db, connect
from app.routes import chat, quiz, health

logging.basicConfig(level=logging.INFO)
@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield

app = FastAPI(title="PHAK Study Assistant", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_credentials=True,
                   allow_methods=["GET", "POST"], allow_headers=["*"])
_requests: dict[str, deque] = defaultdict(deque)

@app.middleware("http")
async def basic_rate_limit(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        key = request.client.host if request.client else "unknown"
        now = time.time()
        queue = _requests[key]
        while queue and queue[0] < now - 60:
            queue.popleft()
        if len(queue) >= 60:
            return JSONResponse(status_code=429, content={"detail": "Too many requests. Please wait a minute and try again."})
        queue.append(now)
    return await call_next(request)

@app.get("/api/documents")
def documents():
    try:
        with connect() as db:
            rows = db.execute("""SELECT document_id,edition,chapter_number,chapter_title,COUNT(*) AS chunks
              FROM chunks GROUP BY document_id,edition,chapter_number,chapter_title
              ORDER BY document_id,chapter_number""").fetchall()
    except Exception:
        rows = []
    unique_docs = {}
    chapter_options = {}
    for r in rows:
        item = unique_docs.setdefault(r["document_id"], {"document_id": r["document_id"], "edition": r["edition"], "chapters": [], "chunk_count": 0})
        item["chunk_count"] += r["chunks"]
        if r["chapter_title"] and r["chapter_title"] not in item["chapters"]:
            item["chapters"].append(r["chapter_title"])
        if r["chapter_number"] and r["chapter_title"]:
            chapter_options[r["chapter_number"]] = {"chapter_number": r["chapter_number"], "title": r["chapter_title"], "document_id": r["document_id"]}
    return {"documents": list(unique_docs.values()), "chapter_count": len({(r["chapter_number"], r["chapter_title"]) for r in rows if r["chapter_title"]}),
            "chapter_options": sorted(chapter_options.values(), key=lambda c: int(c["chapter_number"])),
            "indexed_chunks": sum(r["chunks"] for r in rows)}

@app.get("/api/progress")
def progress():
    with connect() as db:
        rows = db.execute("SELECT quiz_id,created_at,chapter,difficulty,result_json FROM quizzes WHERE result_json IS NOT NULL ORDER BY created_at DESC").fetchall()
    history = []
    totals = {}
    questions_total = correct_total = 0
    for row in rows:
        res = __import__("json").loads(row["result_json"])
        history.append({"quiz_id": row["quiz_id"], "created_at": row["created_at"], "chapter": row["chapter"],
                        "difficulty": row["difficulty"], "score_percentage": res["score_percentage"],
                        "total_questions": res["total_questions"]})
        questions_total += res["total_questions"]
        correct_total += res["correct_answers"]
        for topic in res.get("topic_breakdown", []):
            t = totals.setdefault(topic["chapter"], {"chapter": topic["chapter"], "correct": 0, "total": 0})
            t["correct"] += topic["correct"]
            t["total"] += topic["total"]
    breakdown = [{**v, "accuracy": round(100 * v["correct"] / v["total"]) if v["total"] else 0} for v in totals.values()]
    return {"overall_accuracy": round(100 * correct_total / questions_total) if questions_total else 0,
            "questions_attempted": questions_total, "quiz_count": len(history), "chapter_performance": breakdown,
            "weakest_topics": sorted(breakdown, key=lambda x: x["accuracy"])[:3], "history": history}

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(quiz.router)
