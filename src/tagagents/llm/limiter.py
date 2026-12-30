"""Keeps parallel workers inside a requests-per-minute quota."""

import threading
import time
from collections import deque
from collections.abc import Callable

WINDOW = 61.0  # one second more than the quota window, for clock differences


class RateLimiter:
    """Allows bursts of up to `rpm` calls in any window, then makes callers wait.

    A burst keeps parallel workers parallel. Even spacing would slow down every audit.
    """

    def __init__(
        self,
        rpm: int | None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.rpm = rpm
        self._clock, self._sleep = clock, sleep
        self._sent: deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self) -> float:
        """Take one slot. Returns the seconds spent waiting."""
        return self._wait(room=1, take=True)

    def wait_for_room(self, calls: int) -> float:
        """Wait until a burst of `calls` would go through. Takes no slot."""
        return self._wait(room=calls, take=False)

    def _wait(self, room: int, take: bool) -> float:
        if self.rpm is None:
            return 0.0
        room = min(room, self.rpm)
        waited = 0.0
        while True:
            with self._lock:
                now = self._clock()
                while self._sent and now - self._sent[0] >= WINDOW:
                    self._sent.popleft()
                excess = len(self._sent) + room - self.rpm
                if excess <= 0:
                    if take:
                        self._sent.append(now)
                    return waited
                delay = self._sent[excess - 1] + WINDOW - now
            self._sleep(delay)
            waited += delay
