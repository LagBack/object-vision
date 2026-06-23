"""
Session detection logger.

Keeps an in-memory, bounded record of every detection event for the
current run and supports exporting the full log to JSON on demand
(e.g. for compliance, debugging, or downstream analytics).
"""

from __future__ import annotations

import json
import logging
import time
from collections import deque
from datetime import datetime
from pathlib import Path

from data.models import LogEntry, SessionStats

logger = logging.getLogger(__name__)


class DetectionLogger:
    def __init__(self, max_entries: int = 5000) -> None:
        self._entries: deque[LogEntry] = deque(maxlen=max_entries)
        self.stats = SessionStats()
        self._start_time = time.perf_counter()

    def log(self, object_name: str, confidence: float, track_id: int | None) -> None:
        entry = LogEntry(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            object_name=object_name,
            confidence=confidence,
            track_id=track_id,
        )
        self._entries.append(entry)
        self.stats.register(confidence, track_id)

    def entries(self) -> list[LogEntry]:
        return list(self._entries)

    def recent(self, n: int = 200) -> list[LogEntry]:
        return list(self._entries)[-n:]

    def clear(self) -> None:
        self._entries.clear()
        self.stats.reset()
        self._start_time = time.perf_counter()

    @property
    def runtime_seconds(self) -> float:
        return time.perf_counter() - self._start_time

    def export_json(self, path: Path) -> bool:
        try:
            payload = {
                "exported_at": datetime.now().isoformat(),
                "runtime_seconds": round(self.runtime_seconds, 2),
                "total_detections": self.stats.total_detections,
                "average_confidence": round(self.stats.average_confidence, 4),
                "unique_tracked_objects": len(self.stats.seen_track_ids),
                "entries": [e.to_dict() for e in self._entries],
            }
            path.write_text(json.dumps(payload, indent=2))
            logger.info("Exported %d log entries to %s", len(self._entries), path)
            return True
        except OSError:
            logger.exception("Failed to export log to %s", path)
            return False
