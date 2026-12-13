from talk_to_data_slackbot.engine.ratelimit import RateLimiter


def test_allows_up_to_the_limit_then_blocks():
    now = [0.0]
    limiter = RateLimiter(max_calls=3, window_seconds=60, clock=lambda: now[0])
    assert [limiter.allow("U1") for _ in range(4)] == [True, True, True, False]


def test_each_user_has_their_own_allowance():
    limiter = RateLimiter(max_calls=1, window_seconds=60, clock=lambda: 0.0)
    assert limiter.allow("U1") and limiter.allow("U2")
    assert not limiter.allow("U1")


def test_allowance_returns_after_the_window():
    now = [0.0]
    limiter = RateLimiter(max_calls=1, window_seconds=60, clock=lambda: now[0])
    assert limiter.allow("U1") and not limiter.allow("U1")
    now[0] = 61.0
    assert limiter.allow("U1")


def test_blocked_attempts_do_not_extend_the_block():
    now = [0.0]
    limiter = RateLimiter(max_calls=1, window_seconds=60, clock=lambda: now[0])
    limiter.allow("U1")
    for t in (10.0, 30.0, 59.0):
        now[0] = t
        assert not limiter.allow("U1")
    now[0] = 61.0
    assert limiter.allow("U1")
