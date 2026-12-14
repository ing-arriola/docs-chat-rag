from uuid import uuid4

from app.chain import build_rag_chain
from app.models import Hit
from langchain_core.language_models.fake_chat_models import FakeListChatModel


def test_rag_chain_answers_from_retrieved_hit():
    hit = Hit(
        document_id=uuid4(),
        filename="note.md",
        content="Mara Ellison has been head archivist since 2016.",
        page=None,
        chunk_index=1,
        score=0.8,
    )

    def retrieve(question: str) -> list[Hit]:
        assert "archivist" in question
        return [hit]

    chain = build_rag_chain(
        FakeListChatModel(responses=["Mara Ellison is the head archivist."]),
        retrieve,
    )
    result = chain.invoke({"question": "Who is the archivist?", "history": []})
    assert result["answer"] == "Mara Ellison is the head archivist."
    assert "note.md, chunk 2" in result["context"]
    assert result["hits"] == [hit]
