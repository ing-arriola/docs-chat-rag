from app.config import Settings
from app.embeddings import EMBEDDING_DIM, EMBEDDING_MODEL, QUERY_PROMPT


def test_default_llm_is_the_requested_groq_model(monkeypatch):
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    assert Settings().groq_model == "llama-3.3-70b-versatile"


def test_embedding_contract():
    assert EMBEDDING_MODEL == "BAAI/bge-small-en-v1.5"
    assert EMBEDDING_DIM == 384
    assert QUERY_PROMPT == "Represent this sentence for searching relevant passages: "


def test_origins_are_split_and_trimmed(monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost:3000, https://atrium.netlify.app")
    settings = Settings()
    assert settings.allowed_origin_list == [
        "http://localhost:3000",
        "https://atrium.netlify.app",
    ]
