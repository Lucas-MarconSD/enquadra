"""
Photo Batch Pro
================

Background Worker Base: Placeholder for future worker implementations.
"""

from abc import ABC, abstractmethod
from PySide6.QtCore import QObject, Signal


class BaseWorker(QObject):
    """
    Base worker for long-running background operations.
    """

    started = Signal()
    progress = Signal(int)
    finished = Signal()
    error = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

    @abstractmethod
    def run(self) -> None:
        """The main work method. Must be implemented by subclasses."""
        self.started.emit()
