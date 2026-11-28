from app.services.gemini import answer


def test_chat_empty_sources_does_not_call_model(monkeypatch):
    def fail(_): raise AssertionError("model must not run without supporting passages")
    monkeypatch.setattr("app.services.gemini.generate_json", fail)
    response, sources = answer("Question?", [], [])
    assert "could not find enough supporting information" in response.lower()
    assert sources == []


def test_chat_source_ids_are_constructed_from_retrieval(monkeypatch):
    monkeypatch.setattr("app.services.gemini.generate_json", lambda _: {"answer":"Grounded answer.","source_ids":["S1","S99"]})
    chunk={"document_id":"source","chapter_number":"1","chapter_title":"Basics","section_title":"Lift",
           "printed_page_start":"","printed_page_end":"","pdf_page":"","content":"passage"}
    response, sources=answer("Question?", [], [chunk])
    assert response == "Grounded answer."
    assert sources == [chunk]
