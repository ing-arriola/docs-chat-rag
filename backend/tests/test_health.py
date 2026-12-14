import pytest
from app.schemas import ChatRequest
from pydantic import ValidationError
from tests.conftest import VALID_SESSION


def test_health_is_alive_without_keys(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "skipped"
    assert body["model"] == "skipped"
    assert body["embedding_model"] == "BAAI/bge-small-en-v1.5"
    assert body["llm"] == "llama-3.3-70b-versatile"


def test_documents_require_a_session_and_a_database(client):
    missing = client.get("/documents")
    assert missing.status_code == 400

    listed = client.get("/documents", headers={"X-Session-Id": VALID_SESSION})
    assert listed.status_code == 503

    chat = client.post(
        "/chat",
        headers={"X-Session-Id": VALID_SESSION},
        json={"message": "Who is the archivist?"},
    )
    assert chat.status_code == 503

    blank = client.post(
        "/chat",
        headers={"X-Session-Id": VALID_SESSION},
        json={"message": ""},
    )
    # The session dependency answers before body validation when the database is down.
    assert blank.status_code == 503


def test_blank_chat_message_is_invalid():
    with pytest.raises(ValidationError):
        ChatRequest(message="")
