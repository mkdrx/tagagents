from tagagents.llm.limiter import WINDOW, RateLimiter


class Clock:
    def __init__(self):
        self.now = 0.0

    def sleep(self, seconds):
        self.now += seconds


def limiter(rpm):
    clock = Clock()
    return RateLimiter(rpm, clock=lambda: clock.now, sleep=clock.sleep), clock


def test_burst_is_free_and_the_next_call_waits():
    limit, clock = limiter(3)
    assert [limit.acquire() for _ in range(3)] == [0, 0, 0]
    assert limit.acquire() == WINDOW
    assert clock.now == WINDOW


def test_no_window_ever_exceeds_the_quota():
    limit, clock = limiter(5)
    sent = []
    for n in range(40):
        limit.acquire()
        sent.append(clock.now)
        clock.now += n % 7
    assert all(b - a >= WINDOW for a, b in zip(sent, sent[5:], strict=False))


def test_wait_for_room_takes_no_slot():
    limit, clock = limiter(3)
    limit.acquire()
    assert limit.wait_for_room(2) == 0
    assert limit.wait_for_room(3) == WINDOW
    assert [limit.acquire() for _ in range(3)] == [0, 0, 0]


def test_no_cap_never_waits():
    limit, _ = limiter(None)
    assert sum(limit.acquire() for _ in range(100)) == 0
