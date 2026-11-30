import time
from typing import Dict


class RateLimiter:
    def __init__(self, window_seconds: int = 60):
        self.window_seconds = window_seconds
        self._last_sent: Dict[str, float] = {}

    def should_allow(self, signature: str) -> bool:
        now = time.time()
        last_time = self._last_sent.get(signature)
        if last_time is None or (now - last_time) >= self.window_seconds:
            self._last_sent[signature] = now
            return True
        return False

    def reset(self) -> None:
        self._last_sent.clear()
