"""Small, generic helper functions shared across modules."""

from __future__ import annotations

import time
from collections import deque


class FPSCounter:
    """Rolling-window FPS estimator.

    Uses a deque of recent frame timestamps so the reported FPS reflects
    the last `window` frames rather than a single noisy instantaneous
    measurement.
    """

    def __init__(self, window: int = 30) -> None:
        self._timestamps: deque[float] = deque(maxlen=window)

    def tick(self) -> float:
        now = time.perf_counter()
        self._timestamps.append(now)
        if len(self._timestamps) < 2:
            return 0.0
        elapsed = self._timestamps[-1] - self._timestamps[0]
        if elapsed <= 0:
            return 0.0
        return (len(self._timestamps) - 1) / elapsed


def format_runtime(seconds: float) -> str:
    """Format elapsed seconds as HH:MM:SS."""
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def list_available_cameras(max_index: int = 8) -> list[int]:
    """Probe camera indices 0..max_index and return the ones that open."""
    import cv2

    available = []
    for idx in range(max_index):
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
        if cap is not None and cap.isOpened():
            available.append(idx)
            cap.release()
    return available or [0]
