from fastapi import APIRouter, HTTPException
from app.schemas import QuizStartRequest, QuizAnswerRequest
from app.services.retrieval import retrieve
from app.services.quiz import generate_quiz, save_quiz, public_quiz, submit_quiz, retake_quiz
from app.services.db import connect
import json

router = APIRouter()

@router.post("/api/quiz/start")
def start(body: QuizStartRequest):
    chunks = retrieve(f"PHAK concepts and facts for chapter {body.chapter} {body.difficulty} practice questions", limit=16, chapter=body.chapter)
    if not chunks:
        raise HTTPException(status_code=409, detail="No indexed handbook passages match this topic. Add PHAK source files and rebuild the index.")
    try:
        questions = generate_quiz(chunks, body.number_of_questions, body.difficulty)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    if len(questions) != body.number_of_questions:
        raise HTTPException(status_code=502, detail="Could not generate valid questions from the retrieved handbook passages. Try again.")
    # Only attach citations for source IDs known from this request; answer keys stay in SQLite.
    used_chunks = chunks
    quiz_id = save_quiz(body.chapter, body.difficulty, questions, used_chunks)
    quiz = public_quiz(quiz_id)
    quiz["question_count"] = len(questions)
    return quiz

@router.post("/api/quiz/{quiz_id}/submit")
def submit(quiz_id: str, body: QuizAnswerRequest):
    try:
        result = submit_quiz(quiz_id, body.answers)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if result is None:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    return result

@router.get("/api/quiz/{quiz_id}/results")
def results(quiz_id: str):
    with connect() as db:
        row = db.execute("SELECT result_json FROM quizzes WHERE quiz_id=?", (quiz_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    if not row["result_json"]:
        raise HTTPException(status_code=409, detail="Submit the quiz before viewing answers.")
    return json.loads(row["result_json"])

@router.post("/api/quiz/{quiz_id}/retake")
def retake(quiz_id: str):
    quiz = retake_quiz(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    return quiz
