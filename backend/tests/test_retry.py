from app.retry import call_with_retry


def test_retry_returns_after_a_transient_failure():
    calls = {"n": 0}

    def operation() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionError("closed")
        return "ok"

    assert (
        call_with_retry(
            operation,
            delays=(0, 0, 0),
            errors=(ConnectionError,),
        )
        == "ok"
    )
    assert calls["n"] == 3


def test_retry_raises_after_the_last_attempt():
    def operation() -> None:
        raise ConnectionError("still closed")

    try:
        call_with_retry(operation, delays=(0, 0), errors=(ConnectionError,))
    except ConnectionError as exc:
        assert "still closed" in str(exc)
    else:
        raise AssertionError("expected ConnectionError")
