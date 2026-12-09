"""
Photo Batch Pro
================

Queue Manager: Manages the state of the image processing queue.
"""
import logging
import threading
from typing import List
from collections import OrderedDict

from PySide6.QtCore import QObject, Signal

from models.image_item import ImageItem, ImageStatus

logger = logging.getLogger(__name__)


class QueueManager(QObject):
    """
    Manages the collection of ImageItem objects.

    This class is the single source of truth for the images loaded into
    the application. It emits signals when the queue is modified, allowing
    the UI to reactively update.
    """
    items_added = Signal(list)  # list of ImageItem IDs
    items_removed = Signal(list)  # list of item IDs
    queue_cleared = Signal()
    item_updated = Signal(str)  # item ID
    selection_changed = Signal(str)  # item ID of the single selected item

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: dict[str, ImageItem] = OrderedDict()
        self._selected_item_id: str | None = None
        self._lock = threading.Lock()

    def add_items(self, items: List[ImageItem]) -> None:
        """Adds a list of ImageItems to the queue."""
        new_item_ids = []
        with self._lock:
            for item in items:
                if item.id not in self._items:
                    self._items[item.id] = item
                    new_item_ids.append(item.id)

        if new_item_ids:
            logger.info(f"Added {len(new_item_ids)} items to the queue.")
            self.items_added.emit(new_item_ids)

    def remove_items(self, item_ids: List[str]) -> None:
        """Removes items from the queue by their IDs."""
        removed_ids = []
        with self._lock:
            for item_id in item_ids:
                if item_id in self._items:
                    del self._items[item_id]
                    removed_ids.append(item_id)
        
        # also remove selection
        if self._selected_item_id in removed_ids:
            self.set_selected_item(None)


        if removed_ids:
            logger.info(f"Removed {len(removed_ids)} items from the queue.")
            self.items_removed.emit(removed_ids)

    def clear_queue(self) -> None:
        """Removes all items from the queue."""
        with self._lock:
            self._items.clear()
            self._selected_item_id = None
        logger.info("Queue cleared.")
        self.queue_cleared.emit()
        self.selection_changed.emit("") # Emit with empty string

    def get_item(self, item_id: str) -> ImageItem | None:
        """Retrieves an item by its ID."""
        with self._lock:
            return self._items.get(item_id)

    def get_all_items(self) -> List[ImageItem]:
        """Returns a list of all items in the queue."""
        with self._lock:
            return list(self._items.values())

    def size(self) -> int:
        """Returns the total number of items in the queue."""
        with self._lock:
            return len(self._items)

    def is_empty(self) -> bool:
        """Checks if there are any items in the queue."""
        with self._lock:
            return not self._items

    def update_item_status(self, item_id: str, status: ImageStatus, add: bool = True):
        """
        Adds or removes a status flag from an item.

        :param item_id: The ID of the item to update.
        :param status: The ImageStatus flag to add or remove.
        :param add: If True, adds the status; if False, removes it.
        """
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                return

            original_status = item.status
            if add:
                item.status |= status
            else:
                item.status &= ~status

            if item.status != original_status:
                logger.debug(f"Updated status for item {item_id} to {item.status.name}")
                self.item_updated.emit(item_id)

    def set_selected_item(self, item_id: str | None):
        """
        Sets a single item as selected, deselecting any other.
        This is for the preview panel, not for batch selection.
        """
        with self._lock:
            if self._selected_item_id == item_id:
                return

            # Deselect the old item
            if self._selected_item_id and self._selected_item_id in self._items:
                self._items[self._selected_item_id].status &= ~ImageStatus.SELECTED
                self.item_updated.emit(self._selected_item_id)
            
            # Select the new item
            if item_id and item_id in self._items:
                 self._items[item_id].status |= ImageStatus.SELECTED
                 self.item_updated.emit(item_id)

            self._selected_item_id = item_id
        
        self.selection_changed.emit(item_id or "")


    def toggle_selection(self, item_id: str):
        """Toggles the SELECTED status for a given item."""
        # This now drives the single-selection for the preview
        self.set_selected_item(item_id)

    def get_selected_items(self) -> List[ImageItem]:
        """Returns a list of all items with the SELECTED status."""
        with self._lock:
            return [item for item in self._items.values() if ImageStatus.SELECTED in item.status]

    def set_processing_state(self, item_id: str, state: ImageStatus):
        """Sets a specific processing state, ensuring only one is active."""
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                return
            self._set_processing_state_locked(item_id, item, state)

    def _set_processing_state_locked(self, item_id: str, item: ImageItem, state: ImageStatus):
        """Internal method that sets processing state. Assumes lock is already held."""
        # Define the set of processing-related states
        processing_states = (
            ImageStatus.PENDING,
            ImageStatus.PROCESSING,
            ImageStatus.DONE,
            ImageStatus.ERROR,
            ImageStatus.CANCELLED,
        )

        # Remove all other processing states before adding the new one
        original_status = item.status
        for s in processing_states:
            if s in item.status:
                item.status &= ~s

        item.status |= state

        if item.status != original_status:
            logger.debug(f"Set processing state for item {item_id} to {state.name}")
            self.item_updated.emit(item_id)

    def update_progress(self, item_id: str, percent: int):
        """Updates the progress value for an item."""
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                return

            # Ensure progress is within bounds
            percent = max(0, min(100, percent))

            if item.progress != percent:
                item.progress = percent
                self.item_updated.emit(item_id)

    def mark_completed(self, item_id: str):
        """Marks an item as successfully completed."""
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                return
            self._set_processing_state_locked(item_id, item, ImageStatus.DONE)

    def mark_failed(self, item_id: str, error_message: str):
        """Marks an item as failed and stores the error."""
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                return
            item.error_message = error_message
            logger.error(f"Item {item_id} failed: {error_message}")
            self._set_processing_state_locked(item_id, item, ImageStatus.ERROR)