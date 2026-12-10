"""
Security helpers for SmartFind AI:
- Sliding-window rate limiter
- Audit log recorder
- Role-based permission checks
"""
import json
import threading
import time
from collections import defaultdict, deque
from functools import wraps
from flask import jsonify, request


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by IP + bucket."""

    def __init__(self):
        self._lock = threading.Lock()
        self._hits = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def reset(self):
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def rate_limit(limit: int = 30, window_seconds: int = 60, bucket: str = "default"):
    """Decorator enforcing per-IP rate limits on sensitive endpoints."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            from config import Config
            if not getattr(Config, "RATE_LIMIT_ENABLED", True):
                return fn(*args, **kwargs)

            ip = request.headers.get("X-Forwarded-For", request.remote_addr or "local").split(",")[0].strip()
            key = f"{bucket}:{ip}"
            if not rate_limiter.check(key, limit=limit, window_seconds=window_seconds):
                return (
                    jsonify(
                        {
                            "error": "Too many requests. Please wait a moment before trying again.",
                            "retry_after_seconds": window_seconds,
                        }
                    ),
                    429,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def log_audit_event(
    conn,
    action: str,
    actor_user_id=None,
    target_type: str = "",
    target_id: str = "",
    details: dict = None,
):
    """Persist a security/admin audit trail record safely."""
    try:
        ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip()
    except RuntimeError:
        ip = "system"

    conn.execute(
        """
        INSERT INTO audit_logs (actor_user_id, action, target_type, target_id, ip_address, details_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            actor_user_id,
            action,
            str(target_type),
            str(target_id),
            ip,
            json.dumps(details or {}),
        ),
    )
