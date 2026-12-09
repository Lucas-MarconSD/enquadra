"""
Photo Batch Pro
================

Task Queue: Manages the queue of items for batch processing.
"""
import queue
from typing import List

from models.image_item import ImageItem


class TaskQueue:
    """A thread-safe FIFO queue to manage image processing tasks."""

    def __init__(self, items: List[ImageItem]):
        self._items = queue.Queue()
        for item in items:
            self._items.put(item)
        self._initial_count = len(items)

    def add_task(self, item: ImageItem):
        """
        Adds a single item to the end of the queue.
        Note: This does not update the 'total' count.
        """
        self._items.put(item)

    def next_task(self) -> ImageItem | None:
        """Retrieves and removes the next item from the front of the queue."""
        try:
            return self._items.get_nowait()
        except queue.Empty:
            return None

    def is_empty(self) -> bool:
        """Checks if the queue is empty."""
        return self._items.empty()

    def remaining(self) -> int:
        """Returns the number of items remaining in the queue."""
        return self._items.qsize()

    def total(self) -> int:
        """Returns the total number of items the queue was initialized with."""
        return self._initial_count

    def clear(self):
        """Clears all items from the queue."""
        # Re-initialize the queue to clear it
        self._items = queue.Queue()
