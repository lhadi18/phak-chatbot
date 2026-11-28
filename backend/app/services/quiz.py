import json
from datetime import datetime, timezone
from uuid import uuid4
from app.services.gemini import generate_json
from app.services.citations import citation_from_chunk
from app.services.db import connect


def generate_quiz(chunks: list[dict], count: int, difficulty: str) -> list[dict]:
    passages = [{"id": f"S{i+1}", "chapter": c["chapter_title"], "section": c["section_title"], "text": c["content"]} for i, c in enumerate(chunks)]
    prompt = f"""Create exactly {count} multiple-choice PHAK practice questions at {difficulty} difficulty, answerable only from passages below.
Each must have four choices, exactly one correct choice, a concise explanation, and passage_id from these IDs.
Return JSON {{"questions":[{{"question":"...","choices":["...","...","...","..."],"correct_index":0,"explanation":"...","passage_id":"S1"}}]}}.
Passages: {json.dumps(passages)}"""
    raw = generate_json(prompt).get("questions", [])
    out = []
    for q in raw:
        if not isinstance(q, dict):
            continue
        idx, sid = q.get("correct_index"), q.get("passage_id")
        if (not isinstance(q.get("question"), str) or not q["question"].strip()
            or not isinstance(q.get("choices"), list) or len(q["choices"]) != 4
            or any(not isinstance(choice, str) or not choice.strip() for choice in q["choices"])
            or not isinstance(q.get("explanation"), str) or not q["explanation"].strip()):
            continue
        if type(idx) is not int or idx not in range(4) or sid not in [p["id"] for p in passages]:
            continue
        out.append(q)
    return out[:count]


def save_quiz(chapter: str, difficulty: str, questions: list[dict], chunks: list[dict]) -> str:
    qid = str(uuid4())
    private = []
    for q in questions:
        chunk = chunks[int(q["passage_id"][1:]) - 1]
        private.append({**q, "citation": citation_from_chunk(chunk)})
    with connect() as db:
        db.execute("INSERT INTO quizzes(quiz_id,created_at,chapter,difficulty,questions_json) VALUES(?,?,?,?,?)",
                   (qid, datetime.now(timezone.utc).isoformat(), chapter, difficulty, json.dumps(private)))
    return qid


def public_quiz(quiz_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM quizzes WHERE quiz_id=?", (quiz_id,)).fetchone()
    if not row:
        return None
    qs = json.loads(row["questions_json"])
    return {"quiz_id": quiz_id, "questions": [{"question": q["question"], "choices": q["choices"]} for q in qs]}


def retake_quiz(quiz_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT chapter,difficulty,questions_json FROM quizzes WHERE quiz_id=?", (quiz_id,)).fetchone()
        if not row:
            return None
        new_id = str(uuid4())
        db.execute("INSERT INTO quizzes(quiz_id,created_at,chapter,difficulty,questions_json) VALUES(?,?,?,?,?)",
                   (new_id, datetime.now(timezone.utc).isoformat(), row["chapter"], row["difficulty"], row["questions_json"]))
    return public_quiz(new_id)


def submit_quiz(quiz_id: str, answers: list[int | None]) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM quizzes WHERE quiz_id=?", (quiz_id,)).fetchone()
        if not row:
            return None
        questions = json.loads(row["questions_json"])
        if len(answers) != len(questions):
            raise ValueError(f"Expected {len(questions)} answers.")
        results = []
        for i, q in enumerate(questions):
            choice = answers[i]
            if choice is not None and (type(choice) is not int or choice not in range(4)):
                raise ValueError(f"Answer {i + 1} must be between 0 and 3.")
            correct = choice == q["correct_index"]
            results.append({"question": q["question"], "choices": q["choices"], "selected_index": choice,
                            "correct_index": q["correct_index"], "correct": correct, "explanation": q["explanation"],
                            "citation": q["citation"], "chapter": q["citation"]["chapter"]})
        correct = sum(r["correct"] for r in results)
        result = {"total_questions": len(questions), "correct_answers": correct,
                  "incorrect_answers": len(questions) - correct,
                  "score_percentage": round(correct * 100 / len(questions)) if questions else 0,
                  "topic_breakdown": [], "question_results": results}
        by_chapter = {}
        for r in results:
            entry = by_chapter.setdefault(r["chapter"] or "Unspecified", {"chapter": r["chapter"] or "Unspecified", "correct": 0, "total": 0})
            entry["total"] += 1
            entry["correct"] += int(r["correct"])
        result["topic_breakdown"] = list(by_chapter.values())
        db.execute("UPDATE quizzes SET submitted_json=?,result_json=? WHERE quiz_id=?", (json.dumps(answers), json.dumps(result), quiz_id))
        return result
