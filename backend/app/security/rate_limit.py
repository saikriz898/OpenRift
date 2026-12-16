"""In-memory sliding-window rate limiter and failed-login lockout for auth endpoints."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class AuthRateLimiter:
    """Thread-safe sliding-window throttler and account lockout tracker."""

    def __init__(
        self,
        *,
        login_limit: int = 10,
        register_limit: int = 5,
        window_seconds: int = 60,
        max_failed_attempts: int = 5,
        lockout_seconds: int = 300,
    ) -> None:
        self.login_limit = login_limit
        self.register_limit = register_limit
        self.window_seconds = window_seconds
        self.max_failed_attempts = max_failed_attempts
        self.lockout_seconds = lockout_seconds
        self._lock = threading.Lock()
        self._login_hits: dict[str, deque[float]] = defaultdict(deque)
        self._register_hits: dict[str, deque[float]] = defaultdict(deque)
        self._failed_logins: dict[str, deque[float]] = defaultdict(deque)
        self._locked_until: dict[str, float] = {}

    def _prune(self, dq: deque[float], cutoff: float) -> None:
        while dq and dq[0] <= cutoff:
            dq.popleft()

    def check_register(self, client_key: str) -> int | None:
        """Return Retry-After seconds if registration rate limit exceeded, else None."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._register_hits[client_key]
            self._prune(dq, cutoff)
            if len(dq) >= self.register_limit:
                return max(1, int(self.window_seconds - (now - dq[0])))
            dq.append(now)
        return None

    def check_login(self, client_key: str, account_key: str) -> int | None:
        """Return Retry-After seconds if IP rate limit or account lockout is active."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            lock_exp = self._locked_until.get(account_key)
            if lock_exp is not None:
                if now < lock_exp:
                    return max(1, int(lock_exp - now))
                del self._locked_until[account_key]

            dq = self._login_hits[client_key]
            self._prune(dq, cutoff)
            if len(dq) >= self.login_limit:
                return max(1, int(self.window_seconds - (now - dq[0])))
            dq.append(now)
        return None

    def record_login_failure(self, account_key: str) -> bool:
        """Record a failed login; return True if account lockout was triggered."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._failed_logins[account_key]
            self._prune(dq, cutoff)
            dq.append(now)
            if len(dq) >= self.max_failed_attempts:
                self._locked_until[account_key] = now + self.lockout_seconds
                dq.clear()
                return True
        return False

    def record_login_success(self, account_key: str) -> None:
        """Clear failed-login history upon successful authentication."""
        with self._lock:
            self._failed_logins.pop(account_key, None)
            self._locked_until.pop(account_key, None)
