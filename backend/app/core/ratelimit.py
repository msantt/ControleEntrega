"""Limitador simples em memória (1 processo): N falhas em uma janela => bloqueia por um tempo.
Para vários workers, trocar por Redis mantendo a mesma interface."""
import time
from collections import defaultdict, deque

from app.core.exceptions import TooManyRequests


class AttemptLimiter:
    def __init__(self, max_attempts: int, window_seconds: int):
        self.max, self.window = max_attempts, window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str) -> deque[float]:
        q, now = self._hits[key], time.monotonic()
        while q and now - q[0] > self.window:
            q.popleft()
        return q

    def blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self.max

    def check(self, key: str) -> None:
        if self.blocked(key):
            raise TooManyRequests("Muitas tentativas. Aguarde alguns minutos e tente de novo")

    def fail(self, key: str) -> None:
        self._prune(key).append(time.monotonic())

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)

    def clear(self) -> None:
        self._hits.clear()


login_limiter = AttemptLimiter(max_attempts=5, window_seconds=15 * 60)
reset_limiter = AttemptLimiter(max_attempts=3, window_seconds=15 * 60)
