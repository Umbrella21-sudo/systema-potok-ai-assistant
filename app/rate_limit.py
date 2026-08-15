"""Small process-local guard for the intentionally public demo bot."""
from collections import defaultdict, deque
from time import monotonic


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: int = 60):
        self.limit=limit; self.window_seconds=window_seconds; self._hits=defaultdict(deque)

    def allow(self, key: str) -> bool:
        now=monotonic(); hits=self._hits[key]
        while hits and hits[0] <= now-self.window_seconds: hits.popleft()
        if len(hits) >= self.limit: return False
        hits.append(now); return True
