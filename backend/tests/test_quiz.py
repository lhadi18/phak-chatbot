import json
from app.services import quiz as quiz_service
from app.services.db import init_db, connect


def setup_db(tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.db.settings.database_path", str(tmp_path / "app.db"))
    init_db()


def test_correct_answers_not_returned_initially(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    chunks = [{"document_id":"source","chapter_number":"1","chapter_title":"Basics","section_title":"Lift",
               "printed_page_start":"","printed_page_end":"","pdf_page":"","content":"Lift passage"}]
    questions = [{"question":"What is lift?","choices":["A","B","C","D"],"correct_index":1,"explanation":"Passage says B.","passage_id":"S1"}]
    qid = quiz_service.save_quiz("all","easy",questions,chunks)
    public = quiz_service.public_quiz(qid)
    assert "correct_index" not in str(public)
    assert "explanation" not in str(public)


def test_answer_validation_and_score_calculation(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    chunks = [{"document_id":"source","chapter_number":"1","chapter_title":"Basics","section_title":"Lift",
               "printed_page_start":"","printed_page_end":"","pdf_page":"","content":"Lift passage"}]
    questions = [{"question":"What is lift?","choices":["A","B","C","D"],"correct_index":1,"explanation":"Passage says B.","passage_id":"S1"}]
    qid = quiz_service.save_quiz("all","easy",questions,chunks)
    try:
        quiz_service.submit_quiz(qid, [8])
        assert False, "invalid answer should fail"
    except ValueError:
        pass
    result = quiz_service.submit_quiz(qid, [1])
    assert result["score_percentage"] == 100
    assert result["question_results"][0]["correct_index"] == 1
    assert result["question_results"][0]["citation"]["document"] == "source"


def test_quiz_generation_validates_questions(monkeypatch):
    monkeypatch.setattr(quiz_service, "generate_json", lambda _: {"questions":[
        {"question":"Q?","choices":["a","b","c","d"],"correct_index":0,"explanation":"because","passage_id":"S1"},
        {"question":"bad","choices":["only"],"correct_index":0,"explanation":"x","passage_id":"S1"}]})
    chunks = [{"chapter_title":"Basics","section_title":"Lift","content":"text"}]
    result = quiz_service.generate_quiz(chunks, 2, "easy")
    assert len(result) == 1


def test_quiz_retake_copies_same_questions_without_exposing_key(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    chunks = [{"document_id":"source","chapter_number":"1","chapter_title":"Basics","section_title":"Lift",
               "printed_page_start":"","printed_page_end":"","pdf_page":"","content":"Lift passage"}]
    questions = [{"question":"What is lift?","choices":["A","B","C","D"],"correct_index":1,"explanation":"Because.","passage_id":"S1"}]
    first = quiz_service.save_quiz("all","easy",questions,chunks)
    second = quiz_service.retake_quiz(first)
    assert second["quiz_id"] != first
    assert second["questions"][0]["question"] == "What is lift?"
    assert "correct_index" not in str(second)
