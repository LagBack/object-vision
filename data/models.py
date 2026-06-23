"""Data models used by the logging/statistics layer."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class LogEntry:
    timestamp: str
    object_name: str
    confidence: float
    track_id: int | None

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "object": self.object_name,
            "confidence": round(self.confidence, 4),
            "track_id": self.track_id,
        }


@dataclass
class SessionStats:
    """Running aggregate statistics for the current detection session."""

    total_detections: int = 0
    confidence_sum: float = 0.0
    active_track_ids: set[int] = field(default_factory=set)
    seen_track_ids: set[int] = field(default_factory=set)

    def register(self, confidence: float, track_id: int | None) -> None:
        self.total_detections += 1
        self.confidence_sum += confidence
        if track_id is not None:
            self.seen_track_ids.add(track_id)

    def update_active(self, current_ids: set[int]) -> None:
        self.active_track_ids = current_ids

    @property
    def average_confidence(self) -> float:
        if self.total_detections == 0:
            return 0.0
        return self.confidence_sum / self.total_detections

    def reset(self) -> None:
        self.total_detections = 0
        self.confidence_sum = 0.0
        self.active_track_ids.clear()
        self.seen_track_ids.clear()
