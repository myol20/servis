import hashlib
import math
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from app.core.errors import too_many_requests


@dataclass(frozen=True)
class Limit:
    scope: str
    subject: str
    maximum: int

    @property
    def key(self) -> str:
        digest = hashlib.sha256(self.subject.encode()).hexdigest()
        return f"{self.scope}:{digest}"


class RateLimiter:
    """In-process sliding-window limiter. Subjects are stored only as digests."""

    def __init__(
        self,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 50_000,
    ) -> None:
        self._window = window_seconds
        self._clock = clock
        self._max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _bucket(self, key: str, now: float) -> deque[float]:
        bucket = self._hits.get(key)
        if bucket is None:
            return deque()
        while bucket and bucket[0] <= now - self._window:
            bucket.popleft()
        if not bucket:
            del self._hits[key]
        return bucket

    def _check(self, limits: tuple[Limit, ...], now: float) -> None:
        for limit in limits:
            bucket = self._bucket(limit.key, now)
            if len(bucket) >= limit.maximum:
                raise too_many_requests(math.ceil(bucket[0] + self._window - now))

    def _record(self, limits: tuple[Limit, ...], now: float) -> None:
        if len(self._hits) >= self._max_keys:
            for key in list(self._hits):
                self._bucket(key, now)
            while len(self._hits) >= self._max_keys:
                del self._hits[next(iter(self._hits))]
        for limit in limits:
            self._hits.setdefault(limit.key, deque()).append(now)

    def check(self, *limits: Limit) -> None:
        with self._lock:
            self._check(limits, self._clock())

    def record(self, *limits: Limit) -> None:
        with self._lock:
            self._record(limits, self._clock())

    def consume(self, *limits: Limit) -> None:
        """Atomically reject when over the limit, otherwise count this attempt."""
        with self._lock:
            now = self._clock()
            self._check(limits, now)
            self._record(limits, now)

    def refund(self, *limits: Limit) -> None:
        with self._lock:
            for limit in limits:
                bucket = self._hits.get(limit.key)
                if bucket:
                    bucket.pop()

    def reset(self, *limits: Limit) -> None:
        with self._lock:
            for limit in limits:
                self._hits.pop(limit.key, None)
