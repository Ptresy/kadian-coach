"""Per-process minute limits for shared networks. Never use a client-supplied identity."""

from collections import OrderedDict
from dataclasses import dataclass
from math import ceil
from threading import Lock
from time import monotonic


@dataclass(slots=True)
class _Window:
    end: float
    count: int = 0


class Busy(Exception):
    def __init__(self, seconds):
        self.seconds = max(1, ceil(seconds))
        self.headers = {'Retry-After': str(self.seconds)}
        self.detail = f'操作有点频繁，请在 {self.seconds} 秒后重试。'
        super().__init__(self.detail)


class RequestBudget:
    """Fixed windows shared by the async middleware and sync authentication dependency.

    Reserve one general request before any database lookup. Only a verified
    read releases this reservation. The network ceiling still counts every
    request, including invalid credentials and requests over a personal limit.
    """

    def __init__(self, clock=monotonic, capacity=4096):
        if capacity < 1:
            raise ValueError('capacity must be positive')
        self._clock = clock
        self._capacity = capacity
        self._lock = Lock()
        self._windows = OrderedDict()

    def _take(self, key, maximum, now):
        # Insertion order equals expiration order. Never evict a live counter
        # to make way for a new sender, or a flooded table could reset quotas.
        while self._windows:
            first = next(iter(self._windows.values()))
            if first.end > now:
                break
            self._windows.popitem(last=False)
        window = self._windows.get(key)
        if window is None:
            if len(self._windows) >= self._capacity:
                raise Busy(next(iter(self._windows.values())).end - now)
            self._windows[key] = window = _Window(now + 60)
        if window.count >= maximum:
            raise Busy(window.end - now)
        window.count += 1
        return window

    def begin(self, ip, path):
        with self._lock:
            now = self._clock()
            if path.startswith('/api/auth/'):
                group = 'guest' if path.rstrip('/') == '/api/auth/guest' else 'auth'
                self._take((group, ip), 20, now)
                return None
            self._take(('network', ip), 600, now)
            return self._take(('general', ip), 240, now)

    def verified(self, reservation, owner, method):
        if reservation is None:
            return
        with self._lock:
            if method == 'GET':
                # A late lookup can only change its original window.
                reservation.count -= 1
            self._take(('account', owner), 240, self._clock())
