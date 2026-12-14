"""LCEL chain: grounded prompt, chat model, plain text."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable, RunnableLambda, RunnablePassthrough

from app.citations import format_context
from app.models import Hit
from app.prompts import chat_prompt


def to_messages(history: Sequence[object]) -> list[BaseMessage]:
    messages: list[BaseMessage] = []
    for turn in list(history)[-8:]:
        role = getattr(turn, "role", None)
        content = str(getattr(turn, "content", "")).strip()[:2000]
        if not content:
            continue
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role == "assistant":
            messages.append(AIMessage(content=content))
    return messages


def prepare_inputs(question: str, history: list[BaseMessage], hits: list[Hit]) -> dict:
    return {
        "context": format_context(hits),
        "question": question,
        "history": history,
        "hits": hits,
    }


def build_answer_chain(llm: Runnable) -> Runnable:
    """Streamable answer chain. Retrieval happens before this so citations can lead."""
    return chat_prompt() | llm | StrOutputParser()


def build_rag_chain(llm: Runnable, retrieve: Callable[[str], list[Hit]]) -> Runnable:
    """Full LCEL chain used by tests and non-streaming callers."""

    def prepare(inputs: dict) -> dict:
        question = str(inputs["question"])
        history = inputs.get("history") or []
        if history and not isinstance(history[0], BaseMessage):
            history = to_messages(history)
        return prepare_inputs(question, history, retrieve(question))

    return RunnableLambda(prepare) | RunnablePassthrough.assign(answer=build_answer_chain(llm))


def get_llm():
    from langchain_groq import ChatGroq

    from app.config import get_settings

    settings = get_settings()
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")
    fields = set(getattr(ChatGroq, "model_fields", {}))
    kwargs: dict = {
        "temperature": 0.2,
        "max_tokens": 1024,
        "streaming": True,
        "max_retries": 1,
    }
    if "timeout" in fields:
        kwargs["timeout"] = 60
    elif "request_timeout" in fields:
        kwargs["request_timeout"] = 60
    model_field = "model" if "model" in fields else "model_name"
    kwargs[model_field] = settings.groq_model
    key_field = "groq_api_key" if "groq_api_key" in fields else "api_key"
    kwargs[key_field] = settings.groq_api_key
    return ChatGroq(**kwargs)
