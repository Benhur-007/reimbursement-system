"""Fixed five-minute windows for the single-process local server."""

from hashlib import sha256
from threading import Lock
from time import monotonic


class LoginThrottle:
    def __init__(self):
        self._lock = Lock()
        self._windows = {}

    def reserve(self, username, address):
        key = ("user", sha256(username.casefold().encode()).digest())
        token = object()
        with self._lock:
            now = monotonic()
            # Fixed deadlines follow insertion order. Expire before counting.
            while self._windows:
                oldest = next(iter(self._windows))
                if self._windows[oldest][0] > now:
                    break
                del self._windows[oldest]
            for bucket, limit in ((("source", address), 30), (key, 5)):
                _, attempts = self._windows.setdefault(bucket, (now + 300, []))
                if len(attempts) >= limit:
                    return None
                attempts.append(token)
        return key, token

    def succeeded(self, reservation):
        key, token = reservation
        with self._lock:
            window = self._windows.get(key)
            if window and token in window[1]:
                # Leave newer attempts and the independent address limit intact.
                attempts = window[1]
                del attempts[: attempts.index(token) + 1]
                if not attempts:
                    del self._windows[key]
