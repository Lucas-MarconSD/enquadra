import logging
import math

from PySide6.QtCore import QSize, Qt, QRect, QTimer
from PySide6.QtGui import QMouseEvent, QImage, QPixmap
from PySide6.QtWidgets import QAbstractScrollArea, QWidget

from models.image_item import ImageItem
from services.queue_manager import QueueManager
from services.thumbnail_service import ThumbnailService
from ui.ui_constants import (
    ITEM_WIDTH,
    ITEM_HEIGHT,
    HORIZONTAL_SPACING,
    VERTICAL_SPACING,
    VIRTUALIZATION_BUFFER_ROWS,
    WIDGET_CREATION_BATCH_SIZE,
    THUMBNAIL_WIDTH,
    THUMBNAIL_HEIGHT,
)
from ui.widgets.image_item_widget import ImageItemWidget

logger = logging.getLogger(__name__)


class VirtualQueueView(QAbstractScrollArea):
    """
    A virtualized scroll area for displaying thousands of image items
    without creating widgets for all of them.
    """

    def __init__(
        self,
        queue_manager: QueueManager,
        thumbnail_service: ThumbnailService,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.queue_manager = queue_manager
        self.thumbnail_service = thumbnail_service

        # --- Layout & Sizing ---
        self.item_size = QSize(ITEM_WIDTH, ITEM_HEIGHT)
        self.h_spacing = HORIZONTAL_SPACING
        self.v_spacing = VERTICAL_SPACING
        self._columns = 0
        self._item_list: list[ImageItem] = []
        self._item_rects: list[QRect] = []

        # --- Virtualization State ---
        self._active_widgets: dict[str, ImageItemWidget] = {}
        self._creation_queue: list[tuple[ImageItem, QRect]] = []
        self._creation_timer = QTimer(self)
        self._creation_timer.setSingleShot(True)
        self._creation_timer.setInterval(0)
        
        self._connect_signals()

        self.setViewport(QWidget(self))
        self.viewport().setMouseTracking(True)
        self.verticalScrollBar().valueChanged.connect(self._on_scroll)
        
        self.reload_items()

    def _connect_signals(self):
        self.queue_manager.items_added.connect(self.reload_items)
        self.queue_manager.queue_cleared.connect(self.reload_items)
        self.queue_manager.item_updated.connect(self._on_item_updated)
        self.thumbnail_service.thumbnail_ready.connect(self._on_thumbnail_ready)
        self._creation_timer.timeout.connect(self._process_creation_batch)

    def reload_items(self):
        logger.debug("Reloading all items in VirtualQueueView.")
        # Stop any pending creation from a previous state
        self._creation_timer.stop()
        self._creation_queue.clear()

        # Destroy old widgets before reloading
        for widget in self._active_widgets.values():
            widget.setParent(None)
            widget.deleteLater()
        self._active_widgets.clear()
        
        self._item_list = self.queue_manager.get_all_items()
        self.recalculate_layout()

    def recalculate_layout(self):
        viewport_width = self.viewport().width()
        if viewport_width == 0:
            return

        self._columns = max(1, math.floor((viewport_width - self.h_spacing) / (self.item_size.width() + self.h_spacing)))
        
        self._item_rects.clear()
        total_items = len(self._item_list)
        total_rows = math.ceil(total_items / self._columns) if self._columns > 0 else 0
        
        for i in range(total_items):
            row = i // self._columns
            col = i % self._columns
            x = self.h_spacing + col * (self.item_size.width() + self.h_spacing)
            y = self.v_spacing + row * (self.item_size.height() + self.v_spacing)
            self._item_rects.append(QRect(x, y, self.item_size.width(), self.item_size.height()))

        total_height = total_rows * (self.item_size.height() + self.v_spacing) + self.v_spacing
        self.verticalScrollBar().setRange(0, max(0, total_height - self.viewport().height()))
        self.verticalScrollBar().setPageStep(self.viewport().height())
        
        self.update_visible_widgets()

    def update_visible_widgets(self):
        """The core of the virtualization. Creates/destroys widgets based on visibility."""
        # Stop pending creations from a previous scroll/resize event and clear the queue
        self._creation_timer.stop()
        self._creation_queue.clear()
        
        if not self._item_list or self._columns == 0:
            for widget in self._active_widgets.values():
                widget.setParent(None)
                widget.deleteLater()
            self._active_widgets.clear()
            return

        scroll_y = self.verticalScrollBar().value()
        viewport_height = self.viewport().height()
        row_height = self.item_size.height() + self.v_spacing

        # Calculate the range of visible rows, including a buffer
        first_visible_row = max(0, math.floor(scroll_y / row_height) - VIRTUALIZATION_BUFFER_ROWS)
        last_visible_row = math.ceil((scroll_y + viewport_height) / row_height) + VIRTUALIZATION_BUFFER_ROWS
        
        # Determine the new set of visible item IDs from the visible rows
        start_index = first_visible_row * self._columns
        end_index = (last_visible_row + 1) * self._columns
        
        new_visible_ids = set()
        items_to_create = []
        # Iterate only over the calculated (much smaller) range of items
        for i in range(start_index, end_index):
            if i >= len(self._item_list):
                break
            
            item = self._item_list[i]
            rect = self._item_rects[i]
            new_visible_ids.add(item.id)
            
            widget = self._active_widgets.get(item.id)
            if not widget:
                # Schedule for creation instead of creating it now
                items_to_create.append((item, rect))
            else:
                # Update geometry of existing widget
                widget.setGeometry(rect.translated(0, -scroll_y))
        
        # Populate the main queue and start the timer if there's work to do
        self._creation_queue = items_to_create
        if self._creation_queue:
            self._creation_timer.start()

        # Destroy widgets that are no longer in the visible set
        ids_to_destroy = set(self._active_widgets.keys()) - new_visible_ids
        for item_id in ids_to_destroy:
            widget = self._active_widgets.pop(item_id)
            widget.setParent(None)
            widget.deleteLater()

    def _process_creation_batch(self):
        """Creates a small batch of widgets from the creation queue."""
        if not self._creation_queue:
            return

        scroll_y = self.verticalScrollBar().value()
        batch_size = min(WIDGET_CREATION_BATCH_SIZE, len(self._creation_queue))
        
        items_in_batch = self._creation_queue[:batch_size]
        self._creation_queue = self._creation_queue[batch_size:]

        for item, rect in items_in_batch:
            # Check if widget was created in the meantime (unlikely but safe)
            if item.id in self._active_widgets:
                continue
            
            widget = self._create_widget(item)
            widget.setGeometry(rect.translated(0, -scroll_y))

        # If there are more items, schedule the next batch
        if self._creation_queue:
            self._creation_timer.start()

    def _create_widget(self, item: ImageItem) -> ImageItemWidget:
        widget = ImageItemWidget(parent=self.viewport())
        widget.set_item(item)
        widget.clicked.connect(self._on_item_clicked)
        self._active_widgets[item.id] = widget
        widget.show()
        
        self.thumbnail_service.request_thumbnail(item.id, item.path, QSize(THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT))
        return widget

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.recalculate_layout()

    def _on_scroll(self, value):
        self.update_visible_widgets()

    def _on_item_updated(self, item_id: str):
        if item_id in self._active_widgets:
            widget = self._active_widgets[item_id]
            item = self.queue_manager.get_item(item_id)
            if item:
                 widget.set_item(item)

    def _on_thumbnail_ready(self, item_id: str, image: QImage):
        if item_id in self._active_widgets:
            pixmap = QPixmap.fromImage(image)
            self._active_widgets[item_id].set_thumbnail(pixmap)

    def _on_item_clicked(self, item_id: str):
        """Handles item widget click. Toggles selection."""
        self.queue_manager.toggle_selection(item_id)
