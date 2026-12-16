"""Rate-hit storage.

Any backend only has to provide `record_hit(key, now, window) -> int`. A Redis
backend could replace MemoryStorage later without touching the signals.
"""

import threading
from collections import defaultdict, deque


class MemoryStorage:
    """Per-process, in-memory hit counter.

    Limits: state is lost on restart, and with several worker processes each
    worker keeps its own separate counts.
    """

    _PRUNE_EVERY = 500  # calls between sweeps for clients that went quiet

    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()
        self._calls = 0

    def record_hit(self, key, now, window):
        """Record one hit for `key` and return how many fall inside `window` seconds."""
        with self._lock:
            hits = self._hits[key]
            hits.append(now)
            while hits and now - hits[0] > window:
                hits.popleft()

            self._calls += 1
            if self._calls % self._PRUNE_EVERY == 0:
                self._prune(now, window)

            return len(hits)

    def _prune(self, now, window):
        # Without this, every distinct client ever seen would stay in memory.
        stale = [k for k, h in self._hits.items() if not h or now - h[-1] > window]
        for k in stale:
            del self._hits[k]
