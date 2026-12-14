from app.rate_limit import SlidingWindowLimiter


def test_blocks_inside_the_window_and_allows_after_it():
    limiter = SlidingWindowLimiter()
    assert limiter.allow("ip", limit=2, window_seconds=10, now=100)
    assert limiter.allow("ip", limit=2, window_seconds=10, now=101)
    assert limiter.allow("ip", limit=2, window_seconds=10, now=102) is False
    assert limiter.allow("ip", limit=2, window_seconds=10, now=112)


def test_keys_are_independent():
    limiter = SlidingWindowLimiter()
    assert limiter.allow("a", limit=1, window_seconds=10, now=1)
    assert limiter.allow("b", limit=1, window_seconds=10, now=1)
    assert limiter.allow("a", limit=1, window_seconds=10, now=2) is False
