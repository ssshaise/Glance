"""Glance Mascot / Cursor Companion (Deprecated & Removed).

The floating cursor companion mascot has been removed per user request to ensure
a sleek, minimalist, and lag-free spotlight overlay experience.
This module provides an inert stub for backward compatibility.
"""

from __future__ import annotations
from PySide6.QtWidgets import QWidget


class CursorBuddy(QWidget):
    """Inert stub for CursorBuddy - mascot functionality has been removed."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.hide()

    def awaken(self) -> None:
        pass

    def sleep(self) -> None:
        pass

    def toggle(self) -> bool:
        return False

    def is_awakened(self) -> bool:
        return False

    def set_thinking(self, thinking: bool) -> None:
        pass

    def fly_to(self, target_x: int, target_y: int, duration_ms: int = 500) -> None:
        pass
