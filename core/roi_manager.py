"""
Region of Interest (ROI) management.

Users draw one or more rectangular zones directly on the video preview.
When ROI filtering is enabled, only detections whose center point falls
inside at least one active zone are kept; everything else is discarded
before logging/drawing.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class ROIZone:
    x1: int
    y1: int
    x2: int
    y2: int

    def normalize(self) -> "ROIZone":
        return ROIZone(
            x1=min(self.x1, self.x2),
            y1=min(self.y1, self.y2),
            x2=max(self.x1, self.x2),
            y2=max(self.y1, self.y2),
        )

    def contains_point(self, x: float, y: float) -> bool:
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2


class ROIManager:
    """Holds the set of active ROI zones for the current session."""

    def __init__(self) -> None:
        self.zones: list[ROIZone] = []
        self.enabled: bool = False

    def add_zone(self, x1: int, y1: int, x2: int, y2: int) -> None:
        zone = ROIZone(x1, y1, x2, y2).normalize()
        # Ignore degenerate zones (essentially a click, not a drag).
        if abs(zone.x2 - zone.x1) < 5 or abs(zone.y2 - zone.y1) < 5:
            return
        self.zones.append(zone)

    def clear(self) -> None:
        self.zones.clear()

    def point_in_any_zone(self, x: float, y: float) -> bool:
        if not self.zones:
            return True  # no zones defined => no restriction
        return any(z.contains_point(x, y) for z in self.zones)

    def mask_for(self, shape: tuple[int, int]) -> np.ndarray:
        """Return a binary mask (h, w) with 1s inside any zone."""
        h, w = shape
        mask = np.zeros((h, w), dtype=np.uint8)
        for z in self.zones:
            mask[max(0, z.y1) : min(h, z.y2), max(0, z.x1) : min(w, z.x2)] = 1
        return mask
