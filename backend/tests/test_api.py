from fastapi.testclient import TestClient
from app.main import app


def test_chat_validates_empty_message():
    with TestClient(app) as client:
        response = client.post("/api/chat", json={"message": "", "chapter":"4"})
    assert response.status_code == 422


def test_chat_requires_a_selected_chapter():
    with TestClient(app) as client:
        response = client.post("/api/chat", json={"message":"What is lift?"})
    assert response.status_code == 422


def test_health_reports_service_status():
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_quiz_submit_unknown_id_returns_friendly_404():
    with TestClient(app) as client:
        response = client.post("/api/quiz/missing/submit", json={"answers": []})
    assert response.status_code == 404
    assert response.json()["detail"] == "Quiz not found."
