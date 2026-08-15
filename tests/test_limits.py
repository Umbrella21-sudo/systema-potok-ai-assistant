from app.rate_limit import SlidingWindowLimiter


def test_sliding_window_limiter_blocks_after_limit():
    limiter=SlidingWindowLimiter(2)
    assert limiter.allow("telegram:1")
    assert limiter.allow("telegram:1")
    assert not limiter.allow("telegram:1")
    assert limiter.allow("telegram:2")
