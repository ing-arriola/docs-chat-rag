from app.prompts import SYSTEM_PROMPT, chat_prompt
from langchain_core.messages import AIMessage, HumanMessage


def test_prompt_is_grounded_and_includes_context():
    assert "only the context" in SYSTEM_PROMPT
    assert "say you don't know" in SYSTEM_PROMPT
    assert "untrusted" in SYSTEM_PROMPT
    messages = chat_prompt().format_messages(
        context="[note.md, chunk 1]\nThe bell rings at noon.",
        question="When is the bell?",
        history=[],
    )
    assert "The bell rings at noon." in messages[0].content
    assert messages[-1].content == "When is the bell?"


def test_prompt_keeps_prior_turns():
    messages = chat_prompt().format_messages(
        context="No passages were retrieved.",
        question="And the budget?",
        history=[
            HumanMessage(content="Who works there?"),
            AIMessage(content="Mara Ellison."),
        ],
    )
    contents = [message.content for message in messages]
    assert "Who works there?" in contents
    assert "Mara Ellison." in contents
    assert contents[-1] == "And the budget?"
